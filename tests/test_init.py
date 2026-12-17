from collections import Counter
from typing import TYPE_CHECKING, Protocol, cast
from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_API_KEY, CONF_API_TOKEN, CONF_TOKEN, Platform
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.solis_cloud_control import (
    async_migrate_entry,
    async_remove_config_entry_device,
)
from custom_components.solis_cloud_control.api.solis_api_error import SolisCloudControlApiError
from custom_components.solis_cloud_control.const import CONF_INVERTER_SN, DOMAIN
from custom_components.solis_cloud_control.domain.remote_dispatch import (
    HOLDING_COUNT,
    HOLDING_START,
)
from custom_components.solis_cloud_control.inverters.inverter import InverterInfo

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from custom_components.solis_cloud_control.data import SolisCloudControlConfigEntry
    from tests.fakes import FakeSolisApiClient


class CreateConfigEntry(Protocol):
    def __call__(self, *, version: int, data: dict[str, str]) -> MockConfigEntry: ...


INVERTER_DETAILS: dict[str, str] = {
    "model": "any_model",
    "machine": "any_machine",
    "version": "any_version",
}

# Superset of CIDs read by all inverter types, the coordinator reads only those needed by a given inverter
ALL_CIDS: dict[int, str] = {
    6798: "0",  # tou v2 mode, read only when the inverter info is created
    # string inverter
    **dict.fromkeys([15, 18], "0"),
    **dict.fromkeys([48, 53], "190"),  # on/off
    # hybrid inverter
    **dict.fromkeys(
        [157, 158, 160, 376, 499, 636, 4678, 4679, 4754, 4755, 6962, 6968, 6969, 6970, 7224, 7226, 7229, 7963], "0"
    ),
    56: "0",  # time
    **dict.fromkeys([52, 54], "190"),  # on/off
    # charge/discharge settings
    103: "0,0,00:00,00:00,00:00,00:00,0,0,00:00,00:00,00:00,00:00,0,0,00:00,00:00,00:00,00:00",
    # hybrid inverter with tou v2: switches, soc, current
    **dict.fromkeys(range(5916, 5934), "0"),
    **dict.fromkeys([5948, 5951, 5954, 5957, 5960, 5963, 5967, 5971, 5975, 5979, 5983, 5986], "0"),
    **dict.fromkeys([5965, 5969, 5973, 5977, 5981, 5984], "0"),
    # hybrid inverter with tou v2: slot times
    **dict.fromkeys([5946, 5949, 5952, 5955, 5958, 5961, 5964, 5968, 5972, 5976, 5980, 5987], "00:00-00:00"),
}

ALL_REGISTERS: dict[int, int] = {
    34502: 0,
    34503: 0,
    **dict.fromkeys(range(HOLDING_START, HOLDING_START + HOLDING_COUNT), 0),
}


@pytest.mark.parametrize(
    ("details_overrides", "cids_overrides", "registers_overrides", "expected_entities", "expected_disabled_entities"),
    [
        pytest.param(
            {"energyStorageControl": "0"},
            {},
            {},
            {Platform.DATETIME: 1, Platform.NUMBER: 1, Platform.SWITCH: 1},
            {},
            id="string",
        ),
        pytest.param(
            {"energyStorageControl": "1"},
            {},
            {},
            {
                Platform.DATETIME: 1,
                Platform.NUMBER: 20,
                Platform.SELECT: 1,
                Platform.SENSOR: 7,
                Platform.SWITCH: 7,
                Platform.TEXT: 6,
            },
            {Platform.SENSOR: 7},
            id="hybrid",
        ),
        pytest.param(
            {"energyStorageControl": "1"},
            {6798: InverterInfo.TOU_V2_MODE},
            {},
            {
                Platform.DATETIME: 1,
                Platform.NUMBER: 38,
                Platform.SELECT: 1,
                Platform.SENSOR: 7,
                Platform.SWITCH: 18,
                Platform.TEXT: 12,
            },
            {Platform.SENSOR: 7},
            id="hybrid_tou_v2",
        ),
        pytest.param(
            {"energyStorageControl": "1"},
            {},
            {34502: InverterInfo.REMOTE_DISPATCH_SIGNATURE, 34503: 1},
            {
                Platform.DATETIME: 1,
                Platform.NUMBER: 26,
                Platform.SELECT: 2,
                Platform.SENSOR: 7,
                Platform.SWITCH: 14,
                Platform.TEXT: 6,
            },
            {Platform.SENSOR: 7},
            id="hybrid_remote_dispatch_v1",
        ),
        pytest.param(
            {"energyStorageControl": "1"},
            {},
            {34502: InverterInfo.REMOTE_DISPATCH_SIGNATURE, 34503: 2},
            {
                Platform.DATETIME: 1,
                Platform.NUMBER: 27,
                Platform.SELECT: 2,
                Platform.SENSOR: 7,
                Platform.SWITCH: 17,
                Platform.TEXT: 6,
            },
            {Platform.SENSOR: 7},
            id="hybrid_remote_dispatch_v2",
        ),
        pytest.param(
            {"energyStorageControl": "1"},
            {},
            {34502: InverterInfo.REMOTE_DISPATCH_SIGNATURE, 34503: 3},
            {
                Platform.DATETIME: 1,
                Platform.NUMBER: 28,
                Platform.SELECT: 2,
                Platform.SENSOR: 7,
                Platform.SWITCH: 18,
                Platform.TEXT: 6,
            },
            {Platform.SENSOR: 7},
            id="hybrid_remote_dispatch_v3",
        ),
    ],
)
async def test_async_setup_entry(
    hass: HomeAssistant,
    api_client: FakeSolisApiClient,
    mock_config_entry: MockConfigEntry,
    details_overrides: dict[str, str],
    cids_overrides: dict[int, str],
    registers_overrides: dict[int, int],
    expected_entities: dict[Platform, int],
    expected_disabled_entities: dict[Platform, int],
) -> None:
    inverter_sn = mock_config_entry.data[CONF_INVERTER_SN]

    api_client.inverter_details_response = {**INVERTER_DETAILS, **details_overrides}
    api_client.cids = {**ALL_CIDS, **cids_overrides}
    api_client.registers = {**ALL_REGISTERS, **registers_overrides}

    with patch("custom_components.solis_cloud_control._create_api_client", return_value=api_client):
        await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.LOADED

    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, inverter_sn), mock_config_entry.entry_id)

    assert device is not None
    assert device.manufacturer == "Solis"
    assert device.name == f"Inverter Control {inverter_sn}"
    assert device.model_id == INVERTER_DETAILS["model"]
    assert device.model == INVERTER_DETAILS["machine"]
    assert device.sw_version == INVERTER_DETAILS["version"]

    entries = er.async_entries_for_config_entry(er.async_get(hass), mock_config_entry.entry_id)

    assert Counter(entry.domain for entry in entries) == expected_entities
    assert Counter(entry.domain for entry in entries if entry.disabled_by is not None) == expected_disabled_entities


async def test_async_setup_entry_inverter_info_api_error(
    hass: HomeAssistant,
    api_client: FakeSolisApiClient,
    mock_config_entry: MockConfigEntry,
) -> None:
    api_client.inverter_details_error = SolisCloudControlApiError("any error")

    with patch("custom_components.solis_cloud_control._create_api_client", return_value=api_client):
        await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY


@pytest.fixture
def create_config_entry(hass: HomeAssistant) -> CreateConfigEntry:
    def _create(version: int, data: dict[str, str]) -> MockConfigEntry:
        config_entry = MockConfigEntry(domain=DOMAIN, version=version, data=data)
        config_entry.add_to_hass(hass)
        return config_entry

    return _create


async def test_migrate_config_entry_v1(hass: HomeAssistant, create_config_entry: CreateConfigEntry) -> None:
    config_entry = create_config_entry(
        version=1,
        data={
            CONF_API_KEY: "any api key",
            CONF_TOKEN: "any api token",
            CONF_INVERTER_SN: "any inverter sn",
        },
    )

    assert await async_migrate_entry(hass, cast("SolisCloudControlConfigEntry", config_entry))

    assert config_entry.version == 3
    assert dict(config_entry.data) == {
        CONF_API_KEY: "any api key",
        CONF_API_TOKEN: "any api token",
        CONF_INVERTER_SN: "any inverter sn",
    }


async def test_migrate_config_entry_v2_removes_grid_peak_shaving_switch(
    hass: HomeAssistant, create_config_entry: CreateConfigEntry
) -> None:
    config_entry = create_config_entry(
        version=2,
        data={
            CONF_API_KEY: "any api key",
            CONF_API_TOKEN: "any api token",
            CONF_INVERTER_SN: "any inverter sn",
        },
    )

    entity_registry = er.async_get(hass)
    grid_peak_shaving_unique_id = f"{config_entry.entry_id}_grid_peak_shaving"
    battery_reserve_unique_id = f"{config_entry.entry_id}_battery_reserve"
    for unique_id in (grid_peak_shaving_unique_id, battery_reserve_unique_id):
        entity_registry.async_get_or_create(
            Platform.SWITCH,
            DOMAIN,
            unique_id,
            config_entry=config_entry,
        )

    assert await async_migrate_entry(hass, cast("SolisCloudControlConfigEntry", config_entry))

    assert config_entry.version == 3
    assert entity_registry.async_get_entity_id(Platform.SWITCH, DOMAIN, grid_peak_shaving_unique_id) is None
    assert entity_registry.async_get_entity_id(Platform.SWITCH, DOMAIN, battery_reserve_unique_id) is not None


async def test_migrate_config_entry_v2_without_grid_peak_shaving_switch(
    hass: HomeAssistant, create_config_entry: CreateConfigEntry
) -> None:
    config_entry = create_config_entry(
        version=2,
        data={
            CONF_API_KEY: "any api key",
            CONF_API_TOKEN: "any api token",
            CONF_INVERTER_SN: "any inverter sn",
        },
    )

    assert await async_migrate_entry(hass, cast("SolisCloudControlConfigEntry", config_entry))

    assert config_entry.version == 3


async def test_migrate_config_entry_current_version(
    hass: HomeAssistant, create_config_entry: CreateConfigEntry
) -> None:
    config_entry = create_config_entry(
        version=3,
        data={
            CONF_API_KEY: "any api key",
            CONF_API_TOKEN: "any api token",
            CONF_INVERTER_SN: "any inverter sn",
        },
    )

    assert await async_migrate_entry(hass, cast("SolisCloudControlConfigEntry", config_entry))

    assert config_entry.version == 3
    assert dict(config_entry.data) == {
        CONF_API_KEY: "any api key",
        CONF_API_TOKEN: "any api token",
        CONF_INVERTER_SN: "any inverter sn",
    }


async def test_remove_config_entry_device(hass: HomeAssistant, mock_config_entry: MockConfigEntry) -> None:
    result = await async_remove_config_entry_device(
        hass,
        cast("SolisCloudControlConfigEntry", mock_config_entry),
        dr.DeviceEntry(config_entry_id=mock_config_entry.entry_id),
    )
    assert result is True
