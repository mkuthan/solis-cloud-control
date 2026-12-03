from dataclasses import asdict, replace
from typing import TYPE_CHECKING, cast

import pytest

from custom_components.solis_cloud_control.diagnostics import async_get_config_entry_diagnostics
from custom_components.solis_cloud_control.domain.remote_dispatch import HOLDING_COUNT, HOLDING_START
from custom_components.solis_cloud_control.inverters.inverter import InverterInfo

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    from custom_components.solis_cloud_control.data import SolisCloudControlConfigEntry
    from custom_components.solis_cloud_control.inverters.inverter import Inverter
    from tests.helpers import SetData, SetRegisters


@pytest.fixture
def any_inverter_info(any_inverter_info: InverterInfo) -> InverterInfo:
    return replace(any_inverter_info, remote_dispatch=(InverterInfo.REMOTE_DISPATCH_SIGNATURE, 3))


async def test_diagnostics(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    any_inverter: Inverter,
    set_data: SetData,
    set_registers: SetRegisters,
) -> None:
    await set_data({15: "1"})
    await set_registers({44100: 1})

    diagnostics = await async_get_config_entry_diagnostics(
        hass, cast("SolisCloudControlConfigEntry", setup_integration)
    )

    expected_inverter_info = asdict(any_inverter.info)
    expected_inverter_info["serial_number"] = "**REDACTED**"

    expected_cids = {**dict.fromkeys(setup_integration.runtime_data.coordinator.data.cids), 15: "1"}
    expected_remote_dispatch = {
        **dict.fromkeys(range(HOLDING_START, HOLDING_START + HOLDING_COUNT), 0),
        44100: 1,
    }

    assert diagnostics == {
        "inverter_info": expected_inverter_info,
        "coordinator_data": {
            "cids": expected_cids,
            "remote_dispatch": expected_remote_dispatch,
        },
    }
