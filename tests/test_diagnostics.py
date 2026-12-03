from dataclasses import asdict, replace
from datetime import time
from typing import TYPE_CHECKING, cast

import pytest

from custom_components.solis_cloud_control.diagnostics import async_get_config_entry_diagnostics
from custom_components.solis_cloud_control.inverters.inverter import InverterInfo

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    from custom_components.solis_cloud_control.data import SolisCloudControlConfigEntry
    from custom_components.solis_cloud_control.inverters.inverter import Inverter
    from tests.helpers import SetData, SetRegisters


async def test_diagnostics(
    hass: HomeAssistant, setup_integration: MockConfigEntry, set_data: SetData, any_inverter: Inverter
) -> None:
    await set_data({56: "2026-11-30 12:00:00"})

    diagnostics = await async_get_config_entry_diagnostics(
        hass, cast("SolisCloudControlConfigEntry", setup_integration)
    )

    expected_inverter_info = asdict(any_inverter.info)
    expected_inverter_info["serial_number"] = "**REDACTED**"

    assert diagnostics == {
        "inverter_info": expected_inverter_info,
        "coordinator_data": {
            "cids": {**dict.fromkeys(setup_integration.runtime_data.coordinator.data.cids), 56: "2026-11-30 12:00:00"},
            "remote_dispatch": None,
        },
    }


class TestRemoteDispatchDiagnostics:
    @pytest.fixture
    def any_inverter_info(self, any_inverter_info: InverterInfo) -> InverterInfo:
        return replace(any_inverter_info, remote_dispatch=(InverterInfo.REMOTE_DISPATCH_SIGNATURE, 3))

    async def test_includes_decoded_dispatch_without_register_images(
        self, hass: HomeAssistant, setup_integration: MockConfigEntry, set_registers: SetRegisters
    ) -> None:
        await set_registers({44101: 15, 44105: 2, 44107: 123, 44117: 0x071E})

        diagnostics = await async_get_config_entry_diagnostics(
            hass, cast("SolisCloudControlConfigEntry", setup_integration)
        )

        dispatch = diagnostics["coordinator_data"]["remote_dispatch"]
        assert set(dispatch) == {"version", "settings", "realtime", "periods"}
        assert dispatch["version"] == 3
        assert dispatch["settings"]["failsafe_minutes"] == 15
        assert dispatch["realtime"]["power_w"] == 1230
        assert dispatch["periods"][0]["start"] == time(7, 30)
