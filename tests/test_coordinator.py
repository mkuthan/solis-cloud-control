from dataclasses import replace
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, Mock, patch

import pytest
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.solis_cloud_control.api.solis_api_error import SolisCloudControlApiError
from custom_components.solis_cloud_control.coordinator import SolisCloudControlCoordinator, SolisCloudControlData
from custom_components.solis_cloud_control.domain.remote_dispatch import (
    HOLDING_COUNT,
    HOLDING_START,
    DispatchVersion,
    RemoteDispatch,
)
from custom_components.solis_cloud_control.inverters.inverter import InverterInfo
from custom_components.solis_cloud_control.inverters.inverter_factory import (
    create_remote_dispatch,
)
from custom_components.solis_cloud_control.services.cid_service import CidService, CidServiceError
from custom_components.solis_cloud_control.services.register_service import RegisterService, RegisterServiceError
from tests.helpers import assert_control, assert_registers

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    from custom_components.solis_cloud_control.inverters.inverter import Inverter
    from tests.fakes import FakeSolisApiClient


@pytest.fixture
def any_inverter_info(any_inverter_info: InverterInfo) -> InverterInfo:
    return replace(any_inverter_info, remote_dispatch=(InverterInfo.REMOTE_DISPATCH_SIGNATURE, 3))


@pytest.fixture
def coordinator(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, api_client: FakeSolisApiClient, any_inverter: Inverter
) -> SolisCloudControlCoordinator:
    return SolisCloudControlCoordinator(
        hass=hass,
        config_entry=mock_config_entry,
        cid_service=CidService(api_client, any_inverter),
        register_service=RegisterService(api_client, any_inverter),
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


async def test_async_update_data_decodes_remote_dispatch(
    coordinator: SolisCloudControlCoordinator, api_client: FakeSolisApiClient
) -> None:
    api_client.registers = {HOLDING_START + 1: 15}

    data = await coordinator._async_update_data()

    assert data.remote_dispatch is not None
    assert data.remote_dispatch.settings is not None
    assert data.remote_dispatch.settings.failsafe_minutes == 15


async def test_async_update_data_newer_dispatch_version_uses_latest_layout(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    api_client: FakeSolisApiClient,
    any_inverter: Inverter,
    any_inverter_info: InverterInfo,
) -> None:
    info = replace(any_inverter_info, remote_dispatch=(InverterInfo.REMOTE_DISPATCH_SIGNATURE, 4))
    inverter = replace(any_inverter, info=info, remote_dispatch=create_remote_dispatch(info))
    coordinator = SolisCloudControlCoordinator(
        hass=hass,
        config_entry=mock_config_entry,
        cid_service=CidService(api_client, inverter),
        register_service=RegisterService(api_client, inverter),
    )

    data = await coordinator._async_update_data()

    assert data.remote_dispatch is not None
    assert data.remote_dispatch.version == DispatchVersion.v3()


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
    remote_dispatch = RemoteDispatch.from_holding_registers(DispatchVersion.v3(), [0] * HOLDING_COUNT)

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


async def _load_dispatch(
    coordinator: SolisCloudControlCoordinator, api_client: FakeSolisApiClient, registers: dict[int, int]
) -> RemoteDispatch:
    api_client.registers = registers
    await coordinator.async_refresh()
    assert coordinator.data.remote_dispatch is not None
    return coordinator.data.remote_dispatch


async def test_async_update_dispatch(coordinator: SolisCloudControlCoordinator, api_client: FakeSolisApiClient) -> None:
    dispatch = await _load_dispatch(coordinator, api_client, {})

    with patch.object(coordinator, "async_request_refresh", AsyncMock()) as mock_request_refresh:
        await coordinator.async_update_dispatch(dispatch.with_failsafe_minutes(15))

    assert_registers(api_client, HOLDING_START, (0, 15, 0, 0, 0))
    assert coordinator.data.remote_dispatch is not None
    assert coordinator.data.remote_dispatch.settings is not None
    assert coordinator.data.remote_dispatch.settings.failsafe_minutes == 15
    mock_request_refresh.assert_awaited_once()


async def test_async_update_dispatch_without_changes(
    coordinator: SolisCloudControlCoordinator, api_client: FakeSolisApiClient
) -> None:
    dispatch = await _load_dispatch(coordinator, api_client, {})

    with patch.object(coordinator, "async_request_refresh", AsyncMock()) as mock_request_refresh:
        await coordinator.async_update_dispatch(dispatch)

    assert api_client.registers == {}
    mock_request_refresh.assert_not_awaited()


async def test_async_update_dispatch_service_error(
    coordinator: SolisCloudControlCoordinator, api_client: FakeSolisApiClient
) -> None:
    before = await _load_dispatch(coordinator, api_client, {})
    api_client.control_at_command_error = SolisCloudControlApiError("any error")

    with pytest.raises(RegisterServiceError, match="any error"):
        await coordinator.async_update_dispatch(before.with_failsafe_minutes(15))

    assert coordinator.data.remote_dispatch is before


async def test_async_update_dispatch_without_state(coordinator: SolisCloudControlCoordinator) -> None:
    coordinator.data = SolisCloudControlData()
    dispatch = RemoteDispatch.from_holding_registers(DispatchVersion.v3(), [0] * HOLDING_COUNT)

    with pytest.raises(RegisterServiceError, match="not available"):
        await coordinator.async_update_dispatch(dispatch.with_failsafe_minutes(15))


async def test_dispatch_update_can_start(
    coordinator: SolisCloudControlCoordinator, api_client: FakeSolisApiClient
) -> None:
    dispatch = await _load_dispatch(coordinator, api_client, {HOLDING_START + 1: 5})

    with patch.object(coordinator, "async_request_refresh", AsyncMock()) as mock_request_refresh:
        await coordinator.async_update_dispatch(dispatch.start())

    assert_registers(api_client, HOLDING_START, (1, 5, 0, 0, 0))
    assert coordinator.data.remote_dispatch is not None
    assert coordinator.data.remote_dispatch.settings is not None
    assert coordinator.data.remote_dispatch.settings.enabled is True
    mock_request_refresh.assert_awaited_once()


async def test_dispatch_update_can_stop(
    coordinator: SolisCloudControlCoordinator, api_client: FakeSolisApiClient
) -> None:
    dispatch = await _load_dispatch(
        coordinator, api_client, {HOLDING_START: 1, HOLDING_START + 1: 5, HOLDING_START + 3: 35}
    )

    with patch.object(coordinator, "async_request_refresh", AsyncMock()) as mock_request_refresh:
        await coordinator.async_update_dispatch(dispatch.stop())

    assert_registers(api_client, HOLDING_START, (0, 5, 0, 35, 0))
    assert coordinator.data.remote_dispatch is not None
    assert coordinator.data.remote_dispatch.settings is not None
    assert coordinator.data.remote_dispatch.settings.enabled is False
    mock_request_refresh.assert_awaited_once()
