from dataclasses import asdict
from typing import TYPE_CHECKING

from homeassistant.components.diagnostics import async_redact_data

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from custom_components.solis_cloud_control.data import SolisCloudControlConfigEntry

_TO_REDACT = ["serial_number"]


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,  # noqa: ARG001
    config_entry: SolisCloudControlConfigEntry,
) -> dict:
    coordinator_data = config_entry.runtime_data.coordinator.data
    cids_dict = dict(coordinator_data.cids)

    if coordinator_data.remote_dispatch is not None:
        remote_dispatch_dict = coordinator_data.remote_dispatch.to_dict()
    else:
        remote_dispatch_dict = None

    return {
        "inverter_info": async_redact_data(asdict(config_entry.runtime_data.inverter.info), _TO_REDACT),
        "coordinator_data": {
            "cids": cids_dict,
            "remote_dispatch": remote_dispatch_dict,
        },
    }
