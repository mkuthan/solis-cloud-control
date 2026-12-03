import logging
from dataclasses import replace
from typing import TYPE_CHECKING, Literal

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription

from custom_components.solis_cloud_control.domain.storage_mode import StorageMode

from .entity import RemoteDispatchEntity, SolisCloudControlEntity

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from custom_components.solis_cloud_control.data import SolisCloudControlConfigEntry
    from custom_components.solis_cloud_control.inverters.inverter import (
        InverterAllowExport,
        InverterChargeDischargeSlot,
        InverterChargeDischargeSlots,
        InverterGridPeakShaving,
        InverterMpptScanning,
        InverterOnOff,
        InverterStorageMode,
    )

    from .coordinator import SolisCloudControlCoordinator

_LOGGER = logging.getLogger(__name__)

# Keys mirror the DispatchFunctions fields so a typo fails type checking instead of at runtime.
type RemoteDispatchFunction = Literal[
    "pv_shutdown",
    "digital_output_closed",
    "allow_grid_charge",
    "off_grid_battery_standby",
    "battery_reserve_enabled",
    "disable_discharge",
    "demand_control_enabled",
    "pv_limit_enabled",
]


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    entry: SolisCloudControlConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    inverter = entry.runtime_data.inverter
    coordinator = entry.runtime_data.coordinator

    entities = []

    if inverter.on_off is not None:
        entities.append(
            OnOffSwitch(
                coordinator=coordinator,
                entity_description=SwitchEntityDescription(
                    key="on_off_switch",
                    name="Inverter On/Off",
                    icon="mdi:power",
                ),
                inverter_on_off=inverter.on_off,
            )
        )

    if inverter.allow_export is not None:
        entities.append(
            AllowExportSwitch(
                coordinator=coordinator,
                entity_description=SwitchEntityDescription(
                    key="allow_export_switch",
                    name="Allow Export",
                    icon="mdi:transmission-tower-export",
                ),
                inverter_allow_export=inverter.allow_export,
            )
        )

    charge_discharge_slots = inverter.charge_discharge_slots

    if charge_discharge_slots is not None:
        for i in range(1, charge_discharge_slots.SLOTS_COUNT + 1):
            entities.append(
                SlotV2Switch(
                    coordinator=coordinator,
                    entity_description=SwitchEntityDescription(
                        key=f"slot{i}_charge_switch",
                        name=f"Slot{i} Charge",
                        icon="mdi:battery-plus-outline",
                    ),
                    inverter_charge_discharge_slot=charge_discharge_slots.get_charge_slot(i),
                    inverter_charge_discharge_slots=charge_discharge_slots,
                )
            )
            entities.append(
                SlotV2Switch(
                    coordinator=coordinator,
                    entity_description=SwitchEntityDescription(
                        key=f"slot{i}_discharge_switch",
                        name=f"Slot{i} Discharge",
                        icon="mdi:battery-minus-outline",
                    ),
                    inverter_charge_discharge_slot=charge_discharge_slots.get_discharge_slot(i),
                    inverter_charge_discharge_slots=charge_discharge_slots,
                )
            )

    if inverter.storage_mode is not None:
        entities.append(
            BatteryReserveSwitch(
                coordinator=coordinator,
                entity_description=SwitchEntityDescription(
                    key="battery_reserve",
                    name="Battery Reserve",
                    icon="mdi:battery-heart-outline",
                ),
                inverter_storage_mode=inverter.storage_mode,
            )
        )
        entities.append(
            AllowGridChargingSwitch(
                coordinator=coordinator,
                entity_description=SwitchEntityDescription(
                    key="allow_grid_charging",
                    name="Allow Grid Charging",
                    icon="mdi:battery-charging-outline",
                ),
                inverter_storage_mode=inverter.storage_mode,
            )
        )

    if inverter.storage_mode is not None and not inverter.info.is_tou_v2_enabled:
        entities.append(
            TimeOfUseSwitch(
                coordinator=coordinator,
                entity_description=SwitchEntityDescription(
                    key="time_of_use_switch",
                    name="Time of Use",
                    icon="mdi:clock-check-outline",
                ),
                inverter_storage_mode=inverter.storage_mode,
            )
        )

    if inverter.mppt_scanning is not None:
        entities.append(
            MpptScanningSwitch(
                coordinator=coordinator,
                entity_description=SwitchEntityDescription(
                    key="mppt_scanning_switch",
                    name="MPPT Multi-peak Scanning",
                    icon="mdi:solar-power-variant",
                ),
                inverter_mppt_scanning=inverter.mppt_scanning,
            )
        )

    if inverter.grid_peak_shaving is not None:
        entities.append(
            GridPeakShavingSwitch(
                coordinator=coordinator,
                entity_description=SwitchEntityDescription(
                    key="grid_peak_shaving_switch",
                    name="Grid Peak Shaving",
                    icon="mdi:chart-bell-curve",
                ),
                inverter_grid_peak_shaving=inverter.grid_peak_shaving,
            )
        )

    remote_dispatch = inverter.remote_dispatch

    if remote_dispatch is not None:
        entities.append(
            RemoteDispatchMasterSwitch(
                coordinator=coordinator,
                entity_description=SwitchEntityDescription(
                    key="remote_dispatch_master",
                    name="Remote Dispatch",
                    icon="mdi:timer-play-outline",
                ),
            )
        )
        entities.append(
            RemoteDispatchLimitEnabledSwitch(
                coordinator=coordinator,
                entity_description=SwitchEntityDescription(
                    key="remote_dispatch_import_limit_enabled",
                    name="Remote Dispatch Import Limit Enabled",
                    icon="mdi:transmission-tower-import",
                ),
                limit_type="import",
            )
        )
        entities.append(
            RemoteDispatchLimitEnabledSwitch(
                coordinator=coordinator,
                entity_description=SwitchEntityDescription(
                    key="remote_dispatch_export_limit_enabled",
                    name="Remote Dispatch Export Limit Enabled",
                    icon="mdi:transmission-tower-export",
                ),
                limit_type="export",
            )
        )
        if "pv_shutdown" in remote_dispatch.version.functions:
            entities.append(
                RemoteDispatchFunctionSwitch(
                    coordinator=coordinator,
                    entity_description=SwitchEntityDescription(
                        key="remote_dispatch_pv_shutdown",
                        name="Remote Dispatch PV Shutdown",
                        icon="mdi:solar-power",
                    ),
                    function="pv_shutdown",
                )
            )

        if "digital_output_closed" in remote_dispatch.version.functions:
            entities.append(
                RemoteDispatchFunctionSwitch(
                    coordinator=coordinator,
                    entity_description=SwitchEntityDescription(
                        key="remote_dispatch_digital_output_closed",
                        name="Remote Dispatch Digital Output Closed",
                        icon="mdi:electric-switch-closed",
                    ),
                    function="digital_output_closed",
                )
            )

        if "allow_grid_charge" in remote_dispatch.version.functions:
            entities.append(
                RemoteDispatchFunctionSwitch(
                    coordinator=coordinator,
                    entity_description=SwitchEntityDescription(
                        key="remote_dispatch_allow_grid_charge",
                        name="Remote Dispatch Allow Grid Charge",
                        icon="mdi:battery-charging-outline",
                    ),
                    function="allow_grid_charge",
                )
            )

        if "off_grid_battery_standby" in remote_dispatch.version.functions:
            entities.append(
                RemoteDispatchFunctionSwitch(
                    coordinator=coordinator,
                    entity_description=SwitchEntityDescription(
                        key="remote_dispatch_off_grid_battery_standby",
                        name="Remote Dispatch Off-Grid Battery Standby",
                        icon="mdi:battery-sync-outline",
                    ),
                    function="off_grid_battery_standby",
                )
            )

        if "battery_reserve_enabled" in remote_dispatch.version.functions:
            entities.append(
                RemoteDispatchFunctionSwitch(
                    coordinator=coordinator,
                    entity_description=SwitchEntityDescription(
                        key="remote_dispatch_battery_reserve_enabled",
                        name="Remote Dispatch Battery Reserve",
                        icon="mdi:battery-heart-outline",
                    ),
                    function="battery_reserve_enabled",
                )
            )

        if "disable_discharge" in remote_dispatch.version.functions:
            entities.append(
                RemoteDispatchFunctionSwitch(
                    coordinator=coordinator,
                    entity_description=SwitchEntityDescription(
                        key="remote_dispatch_disable_discharge",
                        name="Remote Dispatch Disable Discharge",
                        icon="mdi:battery-minus-outline",
                    ),
                    function="disable_discharge",
                )
            )

        if "demand_control_enabled" in remote_dispatch.version.functions:
            entities.append(
                RemoteDispatchFunctionSwitch(
                    coordinator=coordinator,
                    entity_description=SwitchEntityDescription(
                        key="remote_dispatch_demand_control_enabled",
                        name="Remote Dispatch Demand Control",
                        icon="mdi:chart-bell-curve",
                    ),
                    function="demand_control_enabled",
                )
            )

        if "pv_limit_enabled" in remote_dispatch.version.functions:
            entities.append(
                RemoteDispatchFunctionSwitch(
                    coordinator=coordinator,
                    entity_description=SwitchEntityDescription(
                        key="remote_dispatch_pv_limit_enabled",
                        name="Remote Dispatch PV Limit Enabled",
                        icon="mdi:solar-power-variant",
                    ),
                    function="pv_limit_enabled",
                )
            )

    async_add_entities(entities)


class OnOffSwitch(SolisCloudControlEntity, SwitchEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: SwitchEntityDescription,
        inverter_on_off: InverterOnOff,
    ) -> None:
        super().__init__(coordinator, entity_description, [inverter_on_off.on_cid, inverter_on_off.off_cid])
        self.inverter_on_off = inverter_on_off

    async def async_turn_on(self, **kwargs) -> None:  # noqa: ANN003, ARG002
        _LOGGER.info("Turn on '%s'", self.name)
        await self.coordinator.control(self.inverter_on_off.on_cid, self.inverter_on_off.on_value)

    async def async_turn_off(self, **kwargs) -> None:  # noqa: ANN003, ARG002
        _LOGGER.info("Turn off '%s'", self.name)
        await self.coordinator.control(self.inverter_on_off.off_cid, self.inverter_on_off.off_value)

    def _update_attrs(self) -> None:
        on_value = self.coordinator.data.cids.get(self.inverter_on_off.on_cid)
        off_value = self.coordinator.data.cids.get(self.inverter_on_off.off_cid)

        same_values = on_value == off_value
        valid_values = self.inverter_on_off.is_valid_value(on_value) and self.inverter_on_off.is_valid_value(off_value)

        self._attr_assumed_state = not (same_values and valid_values)
        self._attr_is_on = on_value == self.inverter_on_off.on_value if same_values and valid_values else None


class AllowExportSwitch(SolisCloudControlEntity, SwitchEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: SwitchEntityDescription,
        inverter_allow_export: InverterAllowExport,
    ) -> None:
        super().__init__(coordinator, entity_description, inverter_allow_export.cid)
        self.inverter_allow_export = inverter_allow_export

    async def async_turn_on(self, **kwargs) -> None:  # noqa: ANN003, ARG002
        old_value = self._calculate_old_value()
        _LOGGER.info("Turn on '%s' (old_value: %s)", self.name, old_value)
        await self.coordinator.control(self.inverter_allow_export.cid, "0", old_value)

    async def async_turn_off(self, **kwargs) -> None:  # noqa: ANN003, ARG002
        old_value = self._calculate_old_value()
        _LOGGER.info("Turn off '%s' (old_value: %s)", self.name, old_value)
        await self.coordinator.control(self.inverter_allow_export.cid, "1", old_value)

    def _calculate_old_value(self) -> str:
        if self.is_on:
            return self.inverter_allow_export.on_value
        else:
            return self.inverter_allow_export.off_value

    def _update_attrs(self) -> None:
        value = self.coordinator.data.cids.get(self.inverter_allow_export.cid)
        self._attr_is_on = value == "0" if value is not None else None


class SlotV2Switch(SolisCloudControlEntity, SwitchEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: SwitchEntityDescription,
        inverter_charge_discharge_slot: InverterChargeDischargeSlot,
        inverter_charge_discharge_slots: InverterChargeDischargeSlots,
    ) -> None:
        super().__init__(coordinator, entity_description, inverter_charge_discharge_slots.all_cids)

        self.inverter_charge_discharge_slot = inverter_charge_discharge_slot
        self.inverter_charge_discharge_slots = inverter_charge_discharge_slots

    async def async_turn_on(self, **kwargs) -> None:  # noqa: ANN003, ARG002
        old_value = self._calculate_old_value()
        _LOGGER.info("Turn on '%s' (old_value: %s)", self.name, old_value)
        await self.coordinator.control(self.inverter_charge_discharge_slot.switch_cid, "1", old_value)

    async def async_turn_off(self, **kwargs) -> None:  # noqa: ANN003, ARG002
        old_value = self._calculate_old_value()
        _LOGGER.info("Turn off '%s' (old_value: %s)", self.name, old_value)
        await self.coordinator.control(self.inverter_charge_discharge_slot.switch_cid, "0", old_value)

    def _calculate_old_value(self) -> str:
        slots = self.inverter_charge_discharge_slots
        data = self.coordinator.data.cids

        slot_states = {
            slots.bit_charge_slot1: data.get(slots.charge_slot1.switch_cid) == "1",
            slots.bit_charge_slot2: data.get(slots.charge_slot2.switch_cid) == "1",
            slots.bit_charge_slot3: data.get(slots.charge_slot3.switch_cid) == "1",
            slots.bit_charge_slot4: data.get(slots.charge_slot4.switch_cid) == "1",
            slots.bit_charge_slot5: data.get(slots.charge_slot5.switch_cid) == "1",
            slots.bit_charge_slot6: data.get(slots.charge_slot6.switch_cid) == "1",
            slots.bit_discharge_slot1: data.get(slots.discharge_slot1.switch_cid) == "1",
            slots.bit_discharge_slot2: data.get(slots.discharge_slot2.switch_cid) == "1",
            slots.bit_discharge_slot3: data.get(slots.discharge_slot3.switch_cid) == "1",
            slots.bit_discharge_slot4: data.get(slots.discharge_slot4.switch_cid) == "1",
            slots.bit_discharge_slot5: data.get(slots.discharge_slot5.switch_cid) == "1",
            slots.bit_discharge_slot6: data.get(slots.discharge_slot6.switch_cid) == "1",
        }

        value = 0
        for bit_position, is_enabled in slot_states.items():
            if is_enabled:
                value |= 1 << bit_position

        return str(value)

    def _update_attrs(self) -> None:
        value = self.coordinator.data.cids.get(self.inverter_charge_discharge_slot.switch_cid)
        self._attr_is_on = value == "1" if value is not None else None


class BatteryReserveSwitch(SolisCloudControlEntity, SwitchEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: SwitchEntityDescription,
        inverter_storage_mode: InverterStorageMode,
    ) -> None:
        super().__init__(coordinator, entity_description, inverter_storage_mode.cid)
        self.inverter_storage_mode = inverter_storage_mode

    async def async_turn_on(self, **kwargs) -> None:  # noqa: ANN003, ARG002
        current_value = self.coordinator.data.cids.get(self.inverter_storage_mode.cid)

        storage_mode = StorageMode.create(current_value)
        if storage_mode is None:
            _LOGGER.warning("Invalid '%s' storage mode: '%s'", self.name, current_value)
            return None

        storage_mode.enable_battery_reserve()

        value_str = storage_mode.to_value()

        _LOGGER.info("Turn on '%s' (value: %s)", self.name, value_str)
        await self.coordinator.control(self.inverter_storage_mode.cid, value_str)

    async def async_turn_off(self, **kwargs) -> None:  # noqa: ANN003, ARG002
        current_value = self.coordinator.data.cids.get(self.inverter_storage_mode.cid)

        storage_mode = StorageMode.create(current_value)
        if storage_mode is None:
            _LOGGER.warning("Invalid '%s' storage mode: '%s'", self.name, current_value)
            return None

        storage_mode.disable_battery_reserve()

        value_str = storage_mode.to_value()

        _LOGGER.info("Turn off '%s' (value: %s)", self.name, value_str)
        await self.coordinator.control(self.inverter_storage_mode.cid, value_str)

    def _update_attrs(self) -> None:
        current_value = self.coordinator.data.cids.get(self.inverter_storage_mode.cid)

        storage_mode = StorageMode.create(current_value)
        if storage_mode is None:
            _LOGGER.warning("Invalid '%s' storage mode: '%s'", self.name, current_value)
            self._attr_is_on = None
        else:
            self._attr_is_on = storage_mode.is_battery_reserve_enabled()


class AllowGridChargingSwitch(SolisCloudControlEntity, SwitchEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: SwitchEntityDescription,
        inverter_storage_mode: InverterStorageMode,
    ) -> None:
        super().__init__(coordinator, entity_description, inverter_storage_mode.cid)
        self.inverter_storage_mode = inverter_storage_mode

    async def async_turn_on(self, **kwargs) -> None:  # noqa: ANN003, ARG002
        current_value = self.coordinator.data.cids.get(self.inverter_storage_mode.cid)

        storage_mode = StorageMode.create(current_value)
        if storage_mode is None:
            _LOGGER.warning("Invalid '%s' storage mode: '%s'", self.name, current_value)
            return None

        storage_mode.enable_allow_grid_charging()

        value_str = storage_mode.to_value()

        _LOGGER.info("Turn on '%s' (value: %s)", self.name, value_str)
        await self.coordinator.control(self.inverter_storage_mode.cid, value_str)

    async def async_turn_off(self, **kwargs) -> None:  # noqa: ANN003, ARG002
        current_value = self.coordinator.data.cids.get(self.inverter_storage_mode.cid)

        storage_mode = StorageMode.create(current_value)
        if storage_mode is None:
            _LOGGER.warning("Invalid '%s' storage mode: '%s'", self.name, current_value)
            return None

        storage_mode.disable_allow_grid_charging()

        value_str = storage_mode.to_value()

        _LOGGER.info("Turn off '%s' (value: %s)", self.name, value_str)
        await self.coordinator.control(self.inverter_storage_mode.cid, value_str)

    def _update_attrs(self) -> None:
        current_value = self.coordinator.data.cids.get(self.inverter_storage_mode.cid)

        storage_mode = StorageMode.create(current_value)
        if storage_mode is None:
            _LOGGER.warning("Invalid '%s' storage mode: '%s'", self.name, current_value)
            self._attr_is_on = None
        else:
            self._attr_is_on = storage_mode.is_allow_grid_charging()


class TimeOfUseSwitch(SolisCloudControlEntity, SwitchEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: SwitchEntityDescription,
        inverter_storage_mode: InverterStorageMode,
    ) -> None:
        super().__init__(coordinator, entity_description, inverter_storage_mode.cid)
        self.inverter_storage_mode = inverter_storage_mode

    async def async_turn_on(self, **kwargs) -> None:  # noqa: ANN003, ARG002
        current_value = self.coordinator.data.cids.get(self.inverter_storage_mode.cid)

        storage_mode = StorageMode.create(current_value)
        if storage_mode is None:
            _LOGGER.warning("Invalid '%s' storage mode: '%s'", self.name, current_value)
            return None

        storage_mode.enable_tou_mode()

        value_str = storage_mode.to_value()

        _LOGGER.info("Turn on '%s' (value: %s)", self.name, value_str)
        await self.coordinator.control(self.inverter_storage_mode.cid, value_str)

    async def async_turn_off(self, **kwargs) -> None:  # noqa: ANN003, ARG002
        current_value = self.coordinator.data.cids.get(self.inverter_storage_mode.cid)

        storage_mode = StorageMode.create(current_value)
        if storage_mode is None:
            _LOGGER.warning("Invalid '%s' storage mode: '%s'", self.name, current_value)
            return None

        storage_mode.disable_tou_mode()

        value_str = storage_mode.to_value()

        _LOGGER.info("Turn off '%s' (value: %s)", self.name, value_str)
        await self.coordinator.control(self.inverter_storage_mode.cid, value_str)

    def _update_attrs(self) -> None:
        current_value = self.coordinator.data.cids.get(self.inverter_storage_mode.cid)

        storage_mode = StorageMode.create(current_value)
        if storage_mode is None:
            _LOGGER.warning("Invalid '%s' storage mode: '%s'", self.name, current_value)
            self._attr_is_on = None
        else:
            self._attr_is_on = storage_mode.is_tou_mode()


class MpptScanningSwitch(SolisCloudControlEntity, SwitchEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: SwitchEntityDescription,
        inverter_mppt_scanning: InverterMpptScanning,
    ) -> None:
        super().__init__(coordinator, entity_description, inverter_mppt_scanning.cid)
        self.inverter_mppt_scanning = inverter_mppt_scanning

    async def async_turn_on(self, **kwargs) -> None:  # noqa: ANN003, ARG002
        old_value = self._calculate_old_value()
        _LOGGER.info("Turn on '%s' (old_value: %s)", self.name, old_value)
        await self.coordinator.control(self.inverter_mppt_scanning.cid, "1", old_value)

    async def async_turn_off(self, **kwargs) -> None:  # noqa: ANN003, ARG002
        old_value = self._calculate_old_value()
        _LOGGER.info("Turn off '%s' (old_value: %s)", self.name, old_value)
        await self.coordinator.control(self.inverter_mppt_scanning.cid, "0", old_value)

    def _calculate_old_value(self) -> str:
        if self.is_on:
            return self.inverter_mppt_scanning.on_value
        else:
            return self.inverter_mppt_scanning.off_value

    def _update_attrs(self) -> None:
        value = self.coordinator.data.cids.get(self.inverter_mppt_scanning.cid)
        self._attr_is_on = value == self.inverter_mppt_scanning.on_value if value is not None else None


class GridPeakShavingSwitch(SolisCloudControlEntity, SwitchEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: SwitchEntityDescription,
        inverter_grid_peak_shaving: InverterGridPeakShaving,
    ) -> None:
        super().__init__(coordinator, entity_description, inverter_grid_peak_shaving.cid)
        self.inverter_grid_peak_shaving = inverter_grid_peak_shaving

    async def async_turn_on(self, **kwargs) -> None:  # noqa: ANN003, ARG002
        old_value = self._calculate_old_value()
        _LOGGER.info("Turn on '%s' (old_value: %s)", self.name, old_value)
        await self.coordinator.control(
            self.inverter_grid_peak_shaving.cid, self.inverter_grid_peak_shaving.on_value, old_value
        )

    async def async_turn_off(self, **kwargs) -> None:  # noqa: ANN003, ARG002
        old_value = self._calculate_old_value()
        _LOGGER.info("Turn off '%s' (old_value: %s)", self.name, old_value)
        await self.coordinator.control(
            self.inverter_grid_peak_shaving.cid, self.inverter_grid_peak_shaving.off_value, old_value
        )

    def _calculate_old_value(self) -> str:
        if self.is_on:
            return self.inverter_grid_peak_shaving.on_value
        else:
            return self.inverter_grid_peak_shaving.off_value

    def _update_attrs(self) -> None:
        value = self.coordinator.data.cids.get(self.inverter_grid_peak_shaving.cid)
        self._attr_is_on = value == self.inverter_grid_peak_shaving.on_value if value is not None else None


class RemoteDispatchMasterSwitch(RemoteDispatchEntity, SwitchEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: SwitchEntityDescription,
    ) -> None:
        super().__init__(coordinator, entity_description)

    async def async_turn_on(self, **kwargs) -> None:  # noqa: ANN003, ARG002
        _LOGGER.info("Turn on '%s'", self.name)
        await self.coordinator.async_update_dispatch(self.dispatch.start())

    async def async_turn_off(self, **kwargs) -> None:  # noqa: ANN003, ARG002
        _LOGGER.info("Turn off '%s'", self.name)
        await self.coordinator.async_update_dispatch(self.dispatch.stop())

    def _update_attrs(self) -> None:
        self._attr_is_on = self.dispatch.settings.enabled


class RemoteDispatchLimitEnabledSwitch(RemoteDispatchEntity, SwitchEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: SwitchEntityDescription,
        limit_type: Literal["import", "export"],
    ) -> None:
        super().__init__(coordinator, entity_description)
        self.limit_type = limit_type

    async def async_turn_on(self, **kwargs) -> None:  # noqa: ANN003, ARG002
        await self._set_enabled(True)

    async def async_turn_off(self, **kwargs) -> None:  # noqa: ANN003, ARG002
        await self._set_enabled(False)

    async def _set_enabled(self, enabled: bool) -> None:
        _LOGGER.info("Set '%s' to %s", self.name, enabled)
        if self.limit_type == "import":
            updated = self.dispatch.with_import_limit_enabled(enabled)
        else:
            updated = self.dispatch.with_export_limit_enabled(enabled)
        await self.coordinator.async_update_dispatch(updated)

    def _update_attrs(self) -> None:
        settings = self.dispatch.settings
        limit = settings.import_limit if self.limit_type == "import" else settings.export_limit
        self._attr_is_on = limit.enabled


class RemoteDispatchFunctionSwitch(RemoteDispatchEntity, SwitchEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: SwitchEntityDescription,
        function: RemoteDispatchFunction,
    ) -> None:
        super().__init__(coordinator, entity_description)
        self.function = function

    async def async_turn_on(self, **kwargs) -> None:  # noqa: ANN003, ARG002
        await self._set_enabled(True)

    async def async_turn_off(self, **kwargs) -> None:  # noqa: ANN003, ARG002
        await self._set_enabled(False)

    async def _set_enabled(self, enabled: bool) -> None:
        _LOGGER.info("Set '%s' to %s", self.name, enabled)
        functions = replace(self.dispatch.realtime.functions, **{self.function: enabled})
        await self.coordinator.async_update_dispatch(
            self.dispatch.with_realtime(replace(self.dispatch.realtime, functions=functions))
        )

    def _update_attrs(self) -> None:
        self._attr_is_on = getattr(self.dispatch.realtime.functions, self.function)
