from dataclasses import replace
from datetime import time
from typing import TYPE_CHECKING

import pytest

from custom_components.solis_cloud_control.api.solis_api_error import SolisCloudControlApiError
from custom_components.solis_cloud_control.inverters.inverter import InverterInfo
from custom_components.solis_cloud_control.services.register_service import RegisterService, RegisterServiceError
from tests.helpers import assert_registers

if TYPE_CHECKING:
    from custom_components.solis_cloud_control.inverters.inverter import Inverter
    from tests.fakes import FakeSolisApiClient

_HOLDING_START = 44100


@pytest.fixture
def any_inverter_info(any_inverter_info: InverterInfo) -> InverterInfo:
    return replace(any_inverter_info, remote_dispatch=(InverterInfo.REMOTE_DISPATCH_MODE, 3))


@pytest.fixture
def register_service(api_client: FakeSolisApiClient, any_inverter: Inverter) -> RegisterService:
    return RegisterService(api_client, any_inverter)


@pytest.fixture
async def loaded_service(register_service: RegisterService) -> RegisterService:
    await register_service.read_all()
    return register_service


async def test_read_all_decodes_remote_dispatch(
    register_service: RegisterService, api_client: FakeSolisApiClient
) -> None:
    api_client.registers = {_HOLDING_START + 1: 15}

    dispatch = await register_service.read_all()

    assert dispatch is not None
    assert dispatch.settings is not None
    assert dispatch.settings.failsafe_minutes == 15
    assert len(register_service._registers) == 100
    assert register_service._registers[_HOLDING_START + 1] == 15


async def test_read_all_normalizes_signed_words(
    register_service: RegisterService, api_client: FakeSolisApiClient
) -> None:
    api_client.registers = {_HOLDING_START: -1, _HOLDING_START + 99: -1}

    await register_service.read_all()

    assert register_service._registers[_HOLDING_START] == 0xFFFF
    assert register_service._registers[_HOLDING_START + 99] == 0xFFFF


async def test_read_all_unknown_version(
    api_client: FakeSolisApiClient, any_inverter: Inverter, any_inverter_info: InverterInfo
) -> None:
    info = replace(any_inverter_info, remote_dispatch=(InverterInfo.REMOTE_DISPATCH_MODE, 4))
    service = RegisterService(api_client, replace(any_inverter, info=info))

    assert await service.read_all() is None


async def test_read_all_without_remote_dispatch(api_client: FakeSolisApiClient, any_inverter: Inverter) -> None:
    api_client.read_registers_error = SolisCloudControlApiError("registers must not be read")
    service = RegisterService(api_client, replace(any_inverter, remote_dispatch_master=None))

    assert await service.read_all() is None


async def test_read_all_api_error(register_service: RegisterService, api_client: FakeSolisApiClient) -> None:
    api_client.read_registers_error = SolisCloudControlApiError("any error")

    with pytest.raises(RegisterServiceError, match="any error"):
        await register_service.read_all()


async def test_update(loaded_service: RegisterService, api_client: FakeSolisApiClient) -> None:
    dispatch = await loaded_service.update(lambda dispatch: dispatch.with_failsafe_minutes(15))

    assert_registers(api_client, _HOLDING_START, (0, 15, 0, 0, 0))
    assert loaded_service._registers[_HOLDING_START + 1] == 15
    assert dispatch.settings is not None
    assert dispatch.settings.failsafe_minutes == 15


async def test_update_without_changes(loaded_service: RegisterService, api_client: FakeSolisApiClient) -> None:
    registers = dict(loaded_service._registers)

    await loaded_service.update(lambda dispatch: dispatch)

    assert api_client.registers == {}
    assert loaded_service._registers == registers


async def test_update_api_error(loaded_service: RegisterService, api_client: FakeSolisApiClient) -> None:
    registers = dict(loaded_service._registers)
    api_client.control_at_command_error = SolisCloudControlApiError("any error")

    with pytest.raises(RegisterServiceError, match="any error"):
        await loaded_service.update(lambda dispatch: dispatch.with_failsafe_minutes(15))

    assert loaded_service._registers == registers


async def test_update_invalid_edit(loaded_service: RegisterService, api_client: FakeSolisApiClient) -> None:
    with pytest.raises(ValueError, match="failsafe"):
        await loaded_service.update(lambda dispatch: dispatch.with_failsafe_minutes(0))

    assert api_client.registers == {}


async def test_update_without_state(register_service: RegisterService, api_client: FakeSolisApiClient) -> None:
    with pytest.raises(RegisterServiceError, match="not available"):
        await register_service.update(lambda dispatch: dispatch)

    assert api_client.registers == {}


async def test_update_realtime(loaded_service: RegisterService, api_client: FakeSolisApiClient) -> None:
    dispatch = await loaded_service.update(lambda dispatch: dispatch.with_realtime_power(1230))

    assert_registers(api_client, 44105, (0, 0, 123, 0, 0, 0, 0, 0))
    assert dispatch.realtime is not None
    assert dispatch.realtime.power_w == 1230


async def test_update_period(loaded_service: RegisterService, api_client: FakeSolisApiClient) -> None:
    dispatch = await loaded_service.update(lambda dispatch: dispatch.with_period_start(6, time(7, 30)))

    assert_registers(api_client, 44186, (0, 0x071E, 0, 0, 0, 0, 0, 0, 0, 0, 0))
    assert dispatch.period(6).start == time(7, 30)


async def test_start(register_service: RegisterService, api_client: FakeSolisApiClient) -> None:
    api_client.registers = {_HOLDING_START + 1: 5}
    await register_service.read_all()

    dispatch = await register_service.start()

    assert_registers(api_client, _HOLDING_START, (1, 5, 0, 0, 0))
    assert register_service._registers[_HOLDING_START] == 1
    assert dispatch.settings is not None
    assert dispatch.settings.enabled is True


async def test_start_requires_failsafe(loaded_service: RegisterService, api_client: FakeSolisApiClient) -> None:
    with pytest.raises(ValueError, match="failsafe"):
        await loaded_service.start()

    assert api_client.registers == {}


async def test_start_api_error(register_service: RegisterService, api_client: FakeSolisApiClient) -> None:
    api_client.registers = {_HOLDING_START + 1: 5}
    await register_service.read_all()
    api_client.control_at_command_error = SolisCloudControlApiError("any error")

    with pytest.raises(RegisterServiceError, match="any error"):
        await register_service.start()

    assert register_service._registers[_HOLDING_START] == 0


async def test_stop(register_service: RegisterService, api_client: FakeSolisApiClient) -> None:
    api_client.registers = {_HOLDING_START: 1, _HOLDING_START + 1: 5, _HOLDING_START + 3: 35}
    await register_service.read_all()

    dispatch = await register_service.stop()

    assert_registers(api_client, _HOLDING_START, (0, 5, 0, 35, 0))
    assert register_service._registers[_HOLDING_START] == 0
    assert dispatch.settings is not None
    assert dispatch.settings.enabled is False


async def test_stop_without_state(register_service: RegisterService) -> None:
    with pytest.raises(RegisterServiceError, match="not available"):
        await register_service.stop()
