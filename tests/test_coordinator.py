from datetime import time
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, Mock, patch

import pytest
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.solis_cloud_control.api.solis_api_error import SolisCloudControlApiError
from custom_components.solis_cloud_control.coordinator import SolisCloudControlCoordinator, SolisCloudControlData
from custom_components.solis_cloud_control.domain.remote_dispatch import (
    HOLDING_COUNT,
    HOLDING_START,
    DispatchCapabilities,
    RemoteDispatch,
)
from custom_components.solis_cloud_control.services.cid_service import CidService, CidServiceError
from custom_components.solis_cloud_control.services.register_service import RegisterService, RegisterServiceError
from custom_components.solis_cloud_control.utils.modbus import build_write_registers_frame
from tests.helpers import assert_control

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    from custom_components.solis_cloud_control.inverters.inverter import Inverter
    from tests.fakes import FakeSolisApiClient


@pytest.fixture
def coordinator(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, api_client: FakeSolisApiClient, any_inverter: Inverter
) -> SolisCloudControlCoordinator:
    return SolisCloudControlCoordinator(
        hass=hass,
        config_entry=mock_config_entry,
        cid_service=CidService(api_client, any_inverter),
        register_service=RegisterService(api_client, any_inverter),
        dispatch_capabilities=DispatchCapabilities(supported=True, version=3),
    )


async def test_async_update_data(
    hass: HomeAssistant,
    coordinator: SolisCloudControlCoordinator,
    api_client: FakeSolisApiClient,
) -> None:
    cids = [*coordinator._cid_service._read_batch_cids(), *coordinator._cid_service._read_cids()]
    api_client.cids = {cid: f"value_{cid}" for cid in cids}

    data = await coordinator._async_update_data()

    assert isinstance(data, SolisCloudControlData)
    assert data.cids == {cid: f"value_{cid}" for cid in cids}
    assert data.remote_dispatch is not None
    assert len(coordinator._registers) == HOLDING_COUNT


async def test_async_update_data_decodes_remote_dispatch(
    coordinator: SolisCloudControlCoordinator, api_client: FakeSolisApiClient
) -> None:
    api_client.registers = {HOLDING_START + 1: 15}

    data = await coordinator._async_update_data()

    assert coordinator._registers[HOLDING_START + 1] == 15
    assert data.remote_dispatch is not None
    assert data.remote_dispatch.settings is not None
    assert data.remote_dispatch.settings.failsafe_minutes == 15


async def test_async_update_data_unknown_dispatch_version(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    api_client: FakeSolisApiClient,
    any_inverter: Inverter,
) -> None:
    coordinator = SolisCloudControlCoordinator(
        hass=hass,
        config_entry=mock_config_entry,
        cid_service=CidService(api_client, any_inverter),
        register_service=RegisterService(api_client, any_inverter),
        dispatch_capabilities=DispatchCapabilities(supported=True, version=4),
    )

    data = await coordinator._async_update_data()

    assert data.remote_dispatch is None


async def test_async_update_data_register_service_error(
    coordinator: SolisCloudControlCoordinator, api_client: FakeSolisApiClient
) -> None:
    any_error = "any register error"
    api_client.read_registers_error = SolisCloudControlApiError(any_error)

    with pytest.raises(UpdateFailed) as exc_info:
        await coordinator._async_update_data()

    assert str(exc_info.value) == any_error


async def test_async_update_data_api_error(
    hass: HomeAssistant, coordinator: SolisCloudControlCoordinator, api_client: FakeSolisApiClient
) -> None:
    any_error = "any error"
    api_client.read_batch_error = SolisCloudControlApiError(any_error)

    with pytest.raises(UpdateFailed) as exc_info:
        await coordinator._async_update_data()

    assert str(exc_info.value) == any_error


async def test_control_success(
    hass: HomeAssistant,
    coordinator: SolisCloudControlCoordinator,
    api_client: FakeSolisApiClient,
) -> None:
    any_cid = 123
    any_value = "any_value"
    any_old_value = "any_old_value"
    any_initial_value = "initial_value"

    coordinator.data = SolisCloudControlData(cids={any_cid: any_initial_value})

    with (
        patch.object(coordinator, "async_request_refresh", AsyncMock()) as mock_request_refresh,
        patch.object(coordinator, "async_set_updated_data", Mock()) as mock_set_updated_data,
    ):
        await coordinator.control(any_cid, any_value, any_old_value)

        mock_set_updated_data.assert_called_once_with(SolisCloudControlData(cids={any_cid: any_value}))
        assert_control(api_client, any_cid, any_value, any_old_value)
        mock_request_refresh.assert_called_once()


async def test_control_preserves_remote_dispatch(coordinator: SolisCloudControlCoordinator) -> None:
    any_cid = 123
    any_value = "any_value"
    remote_dispatch = RemoteDispatch(DispatchCapabilities(supported=True, version=3))

    coordinator.data = SolisCloudControlData(cids={any_cid: "initial_value"}, remote_dispatch=remote_dispatch)

    with (
        patch.object(coordinator, "async_request_refresh", AsyncMock()) as mock_request_refresh,
        patch.object(coordinator, "async_set_updated_data", Mock()) as mock_set_updated_data,
    ):
        await coordinator.control(any_cid, any_value)

        mock_set_updated_data.assert_called_once_with(
            SolisCloudControlData(cids={any_cid: any_value}, remote_dispatch=remote_dispatch)
        )
        mock_request_refresh.assert_called_once()


async def test_control_success_without_data(
    hass: HomeAssistant,
    coordinator: SolisCloudControlCoordinator,
    api_client: FakeSolisApiClient,
) -> None:
    any_cid = 123
    any_value = "any_value"
    any_old_value = "any_old_value"

    with (
        patch.object(coordinator, "async_request_refresh", AsyncMock()) as mock_request_refresh,
        patch.object(coordinator, "async_set_updated_data", Mock()) as mock_set_updated_data,
    ):
        await coordinator.control(any_cid, any_value, any_old_value)

        mock_set_updated_data.assert_not_called()
        assert_control(api_client, any_cid, any_value, any_old_value)
        mock_request_refresh.assert_called_once()


async def test_control_api_error(
    hass: HomeAssistant, coordinator: SolisCloudControlCoordinator, api_client: FakeSolisApiClient
) -> None:
    any_cid = 123
    any_value = "any_value"
    any_old_value = "any_old_value"
    any_initial_value = "initial_value"
    any_error = "any error"

    coordinator.data = SolisCloudControlData(cids={any_cid: any_initial_value})
    api_client.control_error = SolisCloudControlApiError(any_error)

    with (
        patch.object(coordinator, "async_request_refresh", AsyncMock()) as mock_request_refresh,
        patch.object(coordinator, "async_set_updated_data", Mock()) as mock_set_updated_data,
    ):
        with pytest.raises(CidServiceError) as exc_info:
            await coordinator.control(any_cid, any_value, any_old_value)

        assert str(exc_info.value) == any_error

        mock_set_updated_data.assert_called_once_with(SolisCloudControlData(cids={any_cid: any_value}))
        assert any_cid not in api_client.cids
        assert api_client.cids_old == {}
        mock_request_refresh.assert_called_once()


def _dispatch_registers() -> dict[int, int | None]:
    return {HOLDING_START + offset: 0 for offset in range(HOLDING_COUNT)}


async def test_async_update_dispatch(coordinator: SolisCloudControlCoordinator, api_client: FakeSolisApiClient) -> None:
    registers = _dispatch_registers()
    coordinator.data = coordinator._snapshot({}, registers)

    with patch.object(coordinator, "async_request_refresh", AsyncMock()) as mock_request_refresh:
        await coordinator.async_update_dispatch(lambda dispatch: dispatch.with_failsafe_minutes(15))

    assert api_client.at_command_frames == [build_write_registers_frame(HOLDING_START, (0, 15, 0, 0, 0))]
    assert coordinator._registers[HOLDING_START + 1] == 15
    assert coordinator.data is not None
    assert coordinator.data.remote_dispatch is not None
    assert coordinator.data.remote_dispatch.settings is not None
    assert coordinator.data.remote_dispatch.settings.failsafe_minutes == 15
    mock_request_refresh.assert_awaited_once()


async def test_async_update_dispatch_without_changes(
    coordinator: SolisCloudControlCoordinator, api_client: FakeSolisApiClient
) -> None:
    registers = _dispatch_registers()
    coordinator.data = coordinator._snapshot({}, registers)

    with patch.object(coordinator, "async_request_refresh", AsyncMock()) as mock_request_refresh:
        await coordinator.async_update_dispatch(lambda dispatch: dispatch)

    assert api_client.at_command_frames == []
    mock_request_refresh.assert_not_awaited()
    assert coordinator._registers == registers


async def test_async_update_dispatch_service_error(
    coordinator: SolisCloudControlCoordinator, api_client: FakeSolisApiClient
) -> None:
    registers = _dispatch_registers()
    coordinator.data = coordinator._snapshot({}, registers)
    before = coordinator.data.remote_dispatch
    api_client.control_at_command_error = SolisCloudControlApiError("any error")

    with pytest.raises(RegisterServiceError, match="any error"):
        await coordinator.async_update_dispatch(lambda dispatch: dispatch.with_failsafe_minutes(15))

    assert coordinator._registers == registers
    assert coordinator.data.remote_dispatch is before


async def test_async_update_dispatch_invalid_edit(
    coordinator: SolisCloudControlCoordinator, api_client: FakeSolisApiClient
) -> None:
    coordinator.data = coordinator._snapshot({}, _dispatch_registers())

    with pytest.raises(ValueError, match="failsafe"):
        await coordinator.async_update_dispatch(lambda dispatch: dispatch.with_failsafe_minutes(0))

    assert api_client.at_command_frames == []


async def test_async_update_dispatch_without_state(
    coordinator: SolisCloudControlCoordinator, api_client: FakeSolisApiClient
) -> None:
    coordinator.data = SolisCloudControlData()

    with pytest.raises(RegisterServiceError, match="not available"):
        await coordinator.async_update_dispatch(lambda dispatch: dispatch)

    assert api_client.at_command_frames == []


async def test_async_start_dispatch(coordinator: SolisCloudControlCoordinator, api_client: FakeSolisApiClient) -> None:
    registers = _dispatch_registers()
    registers[HOLDING_START + 1] = 5
    coordinator.data = coordinator._snapshot({}, registers)

    with patch.object(coordinator, "async_request_refresh", AsyncMock()) as mock_request_refresh:
        await coordinator.async_start_dispatch()

    assert api_client.at_command_frames == [build_write_registers_frame(HOLDING_START, (1, 5, 0, 0, 0))]
    assert coordinator._registers[HOLDING_START] == 1
    assert coordinator.data is not None
    assert coordinator.data.remote_dispatch is not None
    assert coordinator.data.remote_dispatch.settings is not None
    assert coordinator.data.remote_dispatch.settings.enabled is True
    mock_request_refresh.assert_awaited_once()


async def test_async_start_dispatch_requires_failsafe(
    coordinator: SolisCloudControlCoordinator, api_client: FakeSolisApiClient
) -> None:
    coordinator.data = coordinator._snapshot({}, _dispatch_registers())

    with pytest.raises(ValueError, match="failsafe"):
        await coordinator.async_start_dispatch()

    assert api_client.at_command_frames == []


async def test_async_stop_dispatch(coordinator: SolisCloudControlCoordinator, api_client: FakeSolisApiClient) -> None:
    registers = _dispatch_registers()
    registers[HOLDING_START] = 1
    registers[HOLDING_START + 1] = 5
    registers[HOLDING_START + 3] = 35
    coordinator.data = coordinator._snapshot({}, registers)

    with patch.object(coordinator, "async_request_refresh", AsyncMock()) as mock_request_refresh:
        await coordinator.async_stop_dispatch()

    assert api_client.at_command_frames == [build_write_registers_frame(HOLDING_START, (0, 5, 0, 35, 0))]
    assert coordinator._registers[HOLDING_START] == 0
    assert coordinator.data is not None
    assert coordinator.data.remote_dispatch is not None
    assert coordinator.data.remote_dispatch.settings is not None
    assert coordinator.data.remote_dispatch.settings.enabled is False
    mock_request_refresh.assert_awaited_once()


async def test_async_update_dispatch_realtime(
    coordinator: SolisCloudControlCoordinator, api_client: FakeSolisApiClient
) -> None:
    coordinator.data = coordinator._snapshot({}, _dispatch_registers())

    with patch.object(coordinator, "async_request_refresh", AsyncMock()) as mock_request_refresh:
        await coordinator.async_update_dispatch(lambda dispatch: dispatch.with_realtime_power(1230))

    assert api_client.at_command_frames == [build_write_registers_frame(44105, (0, 0, 123, 0, 0, 0, 0, 0))]
    assert coordinator.data is not None
    assert coordinator.data.remote_dispatch is not None
    assert coordinator.data.remote_dispatch.realtime is not None
    assert coordinator.data.remote_dispatch.realtime.power_w == 1230
    mock_request_refresh.assert_awaited_once()


async def test_async_update_dispatch_period(
    coordinator: SolisCloudControlCoordinator, api_client: FakeSolisApiClient
) -> None:
    coordinator.data = coordinator._snapshot({}, _dispatch_registers())

    with patch.object(coordinator, "async_request_refresh", AsyncMock()) as mock_request_refresh:
        await coordinator.async_update_dispatch(lambda dispatch: dispatch.with_period_start(6, time(7, 30)))

    assert api_client.at_command_frames == [build_write_registers_frame(44186, (0, 0x071E, 0, 0, 0, 0, 0, 0, 0, 0, 0))]
    assert coordinator.data is not None
    assert coordinator.data.remote_dispatch is not None
    assert coordinator.data.remote_dispatch.period(6).start == time(7, 30)
    mock_request_refresh.assert_awaited_once()
