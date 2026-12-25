from dataclasses import replace
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, patch

import pytest

from custom_components.solis_cloud_control.api.solis_api_error import SolisCloudControlApiError
from custom_components.solis_cloud_control.domain.remote_dispatch import DispatchVersion
from custom_components.solis_cloud_control.inverters.inverter import InverterInfo
from custom_components.solis_cloud_control.inverters.inverter_factory import (
    create_remote_dispatch,
)
from custom_components.solis_cloud_control.services.register_service import RegisterService, RegisterServiceError
from tests.helpers import assert_registers

if TYPE_CHECKING:
    from custom_components.solis_cloud_control.domain.remote_dispatch import RemoteDispatch
    from custom_components.solis_cloud_control.inverters.inverter import Inverter
    from tests.fakes import FakeSolisApiClient

_HOLDING_START = 44100


@pytest.fixture
def any_inverter_info(any_inverter_info: InverterInfo) -> InverterInfo:
    return replace(any_inverter_info, remote_dispatch=(InverterInfo.REMOTE_DISPATCH_SIGNATURE, 3))


@pytest.fixture
def register_service(api_client: FakeSolisApiClient, any_inverter: Inverter) -> RegisterService:
    return RegisterService(api_client, any_inverter)


@pytest.fixture
async def remote_dispatch(register_service: RegisterService) -> RemoteDispatch:
    dispatch = await register_service.read_remote_dispatch()
    assert dispatch is not None
    return dispatch


async def test_read_decodes_latest_remote_dispatch(
    register_service: RegisterService, api_client: FakeSolisApiClient
) -> None:
    api_client.registers = {_HOLDING_START + 1: 15}

    first = await register_service.read_remote_dispatch()
    api_client.registers[_HOLDING_START + 1] = 20
    second = await register_service.read_remote_dispatch()

    assert first is not None and first.settings is not None
    assert first.settings.failsafe_minutes == 15
    assert second is not None and second.settings is not None
    assert second.settings.failsafe_minutes == 20


async def test_read_decodes_signed_default_limit(
    register_service: RegisterService, api_client: FakeSolisApiClient
) -> None:
    api_client.registers = {_HOLDING_START + 3: -1}

    dispatch = await register_service.read_remote_dispatch()

    assert dispatch is not None and dispatch.settings is not None
    assert dispatch.settings.import_limit.watts is None


async def test_read_uses_latest_known_layout_for_newer_version(
    api_client: FakeSolisApiClient, any_inverter: Inverter, any_inverter_info: InverterInfo
) -> None:
    info = replace(any_inverter_info, remote_dispatch=(InverterInfo.REMOTE_DISPATCH_SIGNATURE, 4))
    inverter = replace(any_inverter, info=info, remote_dispatch=create_remote_dispatch(info))

    dispatch = await RegisterService(api_client, inverter).read_remote_dispatch()

    assert dispatch is not None
    assert dispatch.version == DispatchVersion.v3()


async def test_read_without_remote_dispatch(api_client: FakeSolisApiClient, any_inverter: Inverter) -> None:
    api_client.read_registers_error = SolisCloudControlApiError("registers must not be read")
    service = RegisterService(api_client, replace(any_inverter, remote_dispatch=None))

    assert await service.read_remote_dispatch() is None


async def test_read_reports_api_error(register_service: RegisterService, api_client: FakeSolisApiClient) -> None:
    api_client.read_registers_error = SolisCloudControlApiError("any error")

    with pytest.raises(RegisterServiceError, match="any error"):
        await register_service.read_remote_dispatch()


async def test_read_rejects_short_register_response(
    register_service: RegisterService, api_client: FakeSolisApiClient
) -> None:
    with (
        patch.object(api_client, "read_registers", AsyncMock(return_value=[0])),
        pytest.raises(RegisterServiceError, match="100 Remote Dispatch holding registers"),
    ):
        await register_service.read_remote_dispatch()


async def test_write_sends_all_changed_blocks_without_a_prior_read(
    api_client: FakeSolisApiClient, any_inverter: Inverter, remote_dispatch: RemoteDispatch
) -> None:
    service = RegisterService(api_client, any_inverter)
    updated = (
        remote_dispatch.with_failsafe_minutes(15).start().with_realtime(replace(remote_dispatch.realtime, power_w=1230))
    )
    api_client.read_registers_error = SolisCloudControlApiError("registers must not be read")

    written = await service.write_remote_dispatch(updated)

    assert_registers(api_client, _HOLDING_START, (1, 15, 0, 0, 0))
    assert_registers(api_client, 44105, (0, 0, 123, 0, 0, 0, 0, 0))
    assert written == updated
    assert written.register_writes() == ()

    api_client.control_at_command_error = SolisCloudControlApiError("acknowledged blocks must not be written again")
    assert await service.write_remote_dispatch(written) == written


async def test_write_without_changes_skips_api(
    register_service: RegisterService, api_client: FakeSolisApiClient, remote_dispatch: RemoteDispatch
) -> None:
    api_client.control_at_command_error = SolisCloudControlApiError("registers must not be written")

    assert await register_service.write_remote_dispatch(remote_dispatch) == remote_dispatch
    assert api_client.registers == {}


async def test_write_reports_api_error(
    register_service: RegisterService, api_client: FakeSolisApiClient, remote_dispatch: RemoteDispatch
) -> None:
    api_client.control_at_command_error = SolisCloudControlApiError("write failed")

    with pytest.raises(RegisterServiceError, match="write failed"):
        await register_service.write_remote_dispatch(remote_dispatch.with_failsafe_minutes(15))

    assert api_client.registers == {}
