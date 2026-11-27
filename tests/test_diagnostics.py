from dataclasses import asdict
from typing import TYPE_CHECKING, cast

from custom_components.solis_cloud_control.diagnostics import async_get_config_entry_diagnostics

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    from custom_components.solis_cloud_control.data import SolisCloudControlConfigEntry
    from custom_components.solis_cloud_control.inverters.inverter import Inverter
    from tests.helpers import SetData


async def test_diagnostics(
    hass: HomeAssistant, setup_integration: MockConfigEntry, set_data: SetData, any_inverter: Inverter
) -> None:
    await set_data({1: "any value"})

    diagnostics = await async_get_config_entry_diagnostics(
        hass, cast("SolisCloudControlConfigEntry", setup_integration)
    )

    expected_inverter_info = asdict(any_inverter.info)
    expected_inverter_info["serial_number"] = "**REDACTED**"

    assert diagnostics == {
        "inverter_info": expected_inverter_info,
        "coordinator_data": asdict(setup_integration.runtime_data.coordinator.data),
    }
    assert diagnostics["coordinator_data"]["cids"][1] == "any value"
    assert diagnostics["coordinator_data"]["remote_dispatch"]["capabilities"] == {"supported": True, "version": 3}
