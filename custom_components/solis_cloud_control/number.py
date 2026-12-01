import logging
from dataclasses import replace
from typing import TYPE_CHECKING, Literal

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberEntityDescription, NumberMode
from homeassistant.const import PERCENTAGE, UnitOfElectricCurrent, UnitOfPower, UnitOfTime

from custom_components.solis_cloud_control.domain.charge_discharge_settings import ChargeDischargeSettings
from custom_components.solis_cloud_control.utils.safe_converters import safe_get_float_value

from .entity import RemoteDispatchEntity, SolisCloudControlEntity

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from custom_components.solis_cloud_control.data import SolisCloudControlConfigEntry
    from custom_components.solis_cloud_control.inverters.inverter import (
        InverterBatteryForceChargeSOC,
        InverterBatteryMaxChargeCurrent,
        InverterBatteryMaxChargeSOC,
        InverterBatteryMaxDischargeCurrent,
        InverterBatteryOverDischargeSOC,
        InverterBatteryRecoverySOC,
        InverterBatteryReserveSOC,
        InverterChargeDischargeSettings,
        InverterChargeDischargeSlot,
        InverterExportCalibration,
        InverterGridPeakShavingPower,
        InverterMaxExportPower,
        InverterMaxOutputPower,
        InverterMpptScanInterval,
        InverterPeakShavingBaselineSOC,
        InverterPeakShavingMaxUsableGridPower,
        InverterPowerLimit,
        InverterRemoteDispatchCommand,
        InverterRemoteDispatchFailsafe,
        InverterRemoteDispatchPowerLimit,
    )

    from .coordinator import SolisCloudControlCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    entry: SolisCloudControlConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    inverter = entry.runtime_data.inverter
    coordinator = entry.runtime_data.coordinator

    entities = []

    charge_discharge_settings = inverter.charge_discharge_settings

    if charge_discharge_settings is not None:
        for i in range(1, charge_discharge_settings.SLOTS_COUNT + 1):
            entities.extend(
                [
                    BatteryCurrentV1(
                        coordinator=coordinator,
                        entity_description=NumberEntityDescription(
                            key=f"slot{i}_charge_current_v1",
                            name=f"Slot{i} Charge Current",
                            icon="mdi:battery-plus-outline",
                        ),
                        inverter_charge_discharge_settings=charge_discharge_settings,
                        inverter_battery_max_charge_discharge_current=inverter.battery_max_charge_current,
                        slot_number=i,
                        slot_type="charge",
                    ),
                    BatteryCurrentV1(
                        coordinator=coordinator,
                        entity_description=NumberEntityDescription(
                            key=f"slot{i}_discharge_current_v1",
                            name=f"Slot{i} Discharge Current",
                            icon="mdi:battery-minus-outline",
                        ),
                        inverter_charge_discharge_settings=charge_discharge_settings,
                        inverter_battery_max_charge_discharge_current=inverter.battery_max_discharge_current,
                        slot_number=i,
                        slot_type="discharge",
                    ),
                ]
            )

    charge_discharge_slots = inverter.charge_discharge_slots

    if charge_discharge_slots is not None:
        for i in range(1, charge_discharge_slots.SLOTS_COUNT + 1):
            entities.extend(
                [
                    BatteryCurrentV2(
                        coordinator=coordinator,
                        entity_description=NumberEntityDescription(
                            key=f"slot{i}_charge_current",  # don't use _v2 suffix for backwards compatibility
                            name=f"Slot{i} Charge Current",
                            icon="mdi:battery-plus-outline",
                        ),
                        inverter_charge_discharge_slot=charge_discharge_slots.get_charge_slot(i),
                        inverter_battery_max_charge_discharge_current=inverter.battery_max_charge_current,
                    ),
                    BatteryCurrentV2(
                        coordinator=coordinator,
                        entity_description=NumberEntityDescription(
                            key=f"slot{i}_discharge_current",  # don't use _v2 suffix for backwards compatibility
                            name=f"Slot{i} Discharge Current",
                            icon="mdi:battery-minus-outline",
                        ),
                        inverter_charge_discharge_slot=charge_discharge_slots.get_discharge_slot(i),
                        inverter_battery_max_charge_discharge_current=inverter.battery_max_discharge_current,
                    ),
                    BatterySocV2(
                        coordinator=coordinator,
                        entity_description=NumberEntityDescription(
                            key=f"slot{i}_charge_soc",  # don't use _v2 suffix for backwards compatibility
                            name=f"Slot{i} Charge SOC",
                            icon="mdi:battery-plus-outline",
                        ),
                        inverter_charge_discharge_slot=charge_discharge_slots.get_charge_slot(i),
                        inverter_battery_over_discharge_soc=inverter.battery_over_discharge_soc,
                        inverter_battery_max_charge_soc=inverter.battery_max_charge_soc,
                    ),
                    BatterySocV2(
                        coordinator=coordinator,
                        entity_description=NumberEntityDescription(
                            key=f"slot{i}_discharge_soc",  # don't use _v2 suffix for backwards compatibility
                            name=f"Slot{i} Discharge SOC",
                            icon="mdi:battery-minus-outline",
                        ),
                        inverter_charge_discharge_slot=charge_discharge_slots.get_discharge_slot(i),
                        inverter_battery_over_discharge_soc=inverter.battery_over_discharge_soc,
                        inverter_battery_max_charge_soc=inverter.battery_max_charge_soc,
                    ),
                ]
            )

    if inverter.battery_force_charge_soc:
        entities.append(
            BatterySocNumber(
                coordinator=coordinator,
                entity_description=NumberEntityDescription(
                    key="battery_force_charge_soc",
                    name="Battery Force Charge SOC",
                    icon="mdi:battery-alert",
                ),
                inverter_battery_soc=inverter.battery_force_charge_soc,
            )
        )
    if inverter.battery_over_discharge_soc:
        entities.append(
            BatterySocNumber(
                coordinator=coordinator,
                entity_description=NumberEntityDescription(
                    key="battery_over_discharge_soc",
                    name="Battery Over Discharge SOC",
                    icon="mdi:battery-50",
                ),
                inverter_battery_soc=inverter.battery_over_discharge_soc,
            )
        )
    if inverter.battery_recovery_soc:
        entities.append(
            BatterySocNumber(
                coordinator=coordinator,
                entity_description=NumberEntityDescription(
                    key="battery_recovery_soc",
                    name="Battery Recovery SOC",
                    icon="mdi:battery-50",
                ),
                inverter_battery_soc=inverter.battery_recovery_soc,
            )
        )
    if inverter.battery_reserve_soc:
        entities.append(
            BatterySocNumber(
                coordinator=coordinator,
                entity_description=NumberEntityDescription(
                    key="battery_reserve_soc",
                    name="Battery Reserve SOC",
                    icon="mdi:battery-50",
                ),
                inverter_battery_soc=inverter.battery_reserve_soc,
            )
        )
    if inverter.battery_max_charge_soc:
        entities.append(
            BatterySocNumber(
                coordinator=coordinator,
                entity_description=NumberEntityDescription(
                    key="battery_max_charge_soc",
                    name="Battery Max Charge SOC",
                    icon="mdi:battery",
                ),
                inverter_battery_soc=inverter.battery_max_charge_soc,
            )
        )
    if inverter.battery_max_charge_current:
        entities.append(
            BatteryMaxCurrentNumber(
                coordinator=coordinator,
                entity_description=NumberEntityDescription(
                    key="battery_max_charge_current",
                    name="Battery Max Charge Current",
                    icon="mdi:battery-arrow-down-outline",
                ),
                inverter_battery_max_current=inverter.battery_max_charge_current,
            )
        )
    if inverter.battery_max_discharge_current:
        entities.append(
            BatteryMaxCurrentNumber(
                coordinator=coordinator,
                entity_description=NumberEntityDescription(
                    key="battery_max_discharge_current",
                    name="Battery Max Discharge Current",
                    icon="mdi:battery-arrow-up-outline",
                ),
                inverter_battery_max_current=inverter.battery_max_discharge_current,
            )
        )

    if inverter.max_output_power is not None:
        entities.append(
            MaxOutputPower(
                coordinator=coordinator,
                entity_description=NumberEntityDescription(
                    key="max_output_power",
                    name="Max Output Power",
                    icon="mdi:lightning-bolt-outline",
                ),
                inverter_max_output_power=inverter.max_output_power,
            )
        )

    if inverter.max_export_power is not None:
        entities.append(
            MaxExportPower(
                coordinator=coordinator,
                entity_description=NumberEntityDescription(
                    key="max_export_power",
                    name="Max Export Power",
                    icon="mdi:transmission-tower-export",
                ),
                inverter_max_export_power=inverter.max_export_power,
            )
        )

    if inverter.export_calibration is not None:
        entities.append(
            ExportCalibration(
                coordinator=coordinator,
                entity_description=NumberEntityDescription(
                    key="export_calibration",
                    name="Export Calibration",
                    icon="mdi:image-filter-tilt-shift",
                ),
                inverter_export_calibration=inverter.export_calibration,
            )
        )

    if inverter.power_limit is not None:
        entities.append(
            PowerLimit(
                coordinator=coordinator,
                entity_description=NumberEntityDescription(
                    key="power_limit",
                    name="Power Limit",
                    icon="mdi:transmission-tower-export",
                ),
                inverter_power_limit=inverter.power_limit,
            )
        )

    if inverter.mppt_scan_interval is not None:
        entities.append(
            MpptScanIntervalNumber(
                coordinator=coordinator,
                entity_description=NumberEntityDescription(
                    key="mppt_scan_interval",
                    name="MPPT Multi-peak Scan Interval",
                    icon="mdi:timer-refresh-outline",
                ),
                inverter_mppt_scan_interval=inverter.mppt_scan_interval,
            )
        )

    if inverter.peak_shaving_max_usable_grid_power is not None:
        entities.append(
            PeakShavingMaxUsableGridPower(
                coordinator=coordinator,
                entity_description=NumberEntityDescription(
                    key="peak_shaving_max_usable_grid_power",
                    name="Peak Shaving Max Usable Grid Power",
                    icon="mdi:transmission-tower-import",
                ),
                inverter_peak_shaving_max_usable_grid_power=inverter.peak_shaving_max_usable_grid_power,
            )
        )

    if inverter.peak_shaving_baseline_soc is not None:
        entities.append(
            BatterySocNumber(
                coordinator=coordinator,
                entity_description=NumberEntityDescription(
                    key="peak_shaving_baseline_soc",
                    name="Peak Shaving Baseline SOC",
                    icon="mdi:battery-50",
                ),
                inverter_battery_soc=inverter.peak_shaving_baseline_soc,
            )
        )

    if inverter.grid_peak_shaving_power is not None:
        entities.append(
            GridPeakShavingPower(
                coordinator=coordinator,
                entity_description=NumberEntityDescription(
                    key="grid_peak_shaving_power",
                    name="Grid Peak Shaving Power",
                    icon="mdi:transmission-tower-import",
                ),
                inverter_grid_peak_shaving_power=inverter.grid_peak_shaving_power,
            )
        )

    if inverter.remote_dispatch_failsafe is not None:
        entities.append(
            RemoteDispatchFailsafe(
                coordinator=coordinator,
                entity_description=NumberEntityDescription(
                    key="remote_dispatch_failsafe",
                    name="Remote Dispatch Failsafe",
                    icon="mdi:timer-alert-outline",
                ),
                inverter_remote_dispatch_failsafe=inverter.remote_dispatch_failsafe,
            )
        )

    if inverter.remote_dispatch_import_limit is not None:
        entities.append(
            RemoteDispatchPowerLimit(
                coordinator=coordinator,
                entity_description=NumberEntityDescription(
                    key="remote_dispatch_import_limit",
                    name="Remote Dispatch Import Limit",
                    icon="mdi:transmission-tower-import",
                ),
                inverter_remote_dispatch_power_limit=inverter.remote_dispatch_import_limit,
                limit_type="import",
            )
        )

    if inverter.remote_dispatch_export_limit is not None:
        entities.append(
            RemoteDispatchPowerLimit(
                coordinator=coordinator,
                entity_description=NumberEntityDescription(
                    key="remote_dispatch_export_limit",
                    name="Remote Dispatch Export Limit",
                    icon="mdi:transmission-tower-export",
                ),
                inverter_remote_dispatch_power_limit=inverter.remote_dispatch_export_limit,
                limit_type="export",
            )
        )

    remote_dispatch_realtime = inverter.remote_dispatch_realtime

    if remote_dispatch_realtime is not None:
        remote_dispatch_version = inverter.info.remote_dispatch_version

        entities.extend(
            [
                RemoteDispatchPower(
                    coordinator=coordinator,
                    entity_description=NumberEntityDescription(
                        key="remote_dispatch_power",
                        name="Remote Dispatch Power",
                        icon="mdi:flash",
                    ),
                    inverter_remote_dispatch_command=remote_dispatch_realtime,
                ),
                RemoteDispatchSocLimit(
                    coordinator=coordinator,
                    entity_description=NumberEntityDescription(
                        key="remote_dispatch_soc_min",
                        name="Remote Dispatch SOC Min",
                        icon="mdi:battery-arrow-down",
                    ),
                    inverter_remote_dispatch_command=remote_dispatch_realtime,
                    limit_type="min",
                ),
                RemoteDispatchSocLimit(
                    coordinator=coordinator,
                    entity_description=NumberEntityDescription(
                        key="remote_dispatch_soc_max",
                        name="Remote Dispatch SOC Max",
                        icon="mdi:battery-arrow-up",
                    ),
                    inverter_remote_dispatch_command=remote_dispatch_realtime,
                    limit_type="max",
                ),
            ]
        )

        if remote_dispatch_version >= 2:
            entities.append(
                RemoteDispatchReserveSoc(
                    coordinator=coordinator,
                    entity_description=NumberEntityDescription(
                        key="remote_dispatch_reserve_soc",
                        name="Remote Dispatch Battery Reserve SOC",
                        icon="mdi:battery-heart-outline",
                    ),
                    inverter_remote_dispatch_command=remote_dispatch_realtime,
                )
            )

        if remote_dispatch_version >= 3:
            entities.append(
                RemoteDispatchPvLimit(
                    coordinator=coordinator,
                    entity_description=NumberEntityDescription(
                        key="remote_dispatch_pv_limit",
                        name="Remote Dispatch PV Limit",
                        icon="mdi:solar-power-variant",
                    ),
                    inverter_remote_dispatch_command=remote_dispatch_realtime,
                )
            )

    async_add_entities(entities)


class BatteryCurrentV1(SolisCloudControlEntity, NumberEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: NumberEntityDescription,
        inverter_charge_discharge_settings: InverterChargeDischargeSettings,
        inverter_battery_max_charge_discharge_current: InverterBatteryMaxChargeCurrent
        | InverterBatteryMaxDischargeCurrent
        | None,
        slot_number: int,
        slot_type: Literal["charge", "discharge"],
    ) -> None:
        super().__init__(coordinator, entity_description, inverter_charge_discharge_settings.cid)
        self._attr_native_min_value = inverter_charge_discharge_settings.current_min_value
        self._attr_native_max_value = inverter_charge_discharge_settings.current_max_value
        self._attr_native_step = inverter_charge_discharge_settings.current_step
        self._attr_device_class = NumberDeviceClass.CURRENT
        self._attr_native_unit_of_measurement = UnitOfElectricCurrent.AMPERE
        self._attr_mode = NumberMode.BOX

        self.inverter_charge_discharge_settings = inverter_charge_discharge_settings
        self.inverter_battery_max_charge_discharge_current = inverter_battery_max_charge_discharge_current
        self.slot_number = slot_number
        self.slot_type = slot_type

    async def async_set_native_value(self, value: float) -> None:
        current_value = self.coordinator.data.cids.get(self.inverter_charge_discharge_settings.cid)
        charge_discharge_settings = ChargeDischargeSettings.create(current_value)

        if charge_discharge_settings is None:
            _LOGGER.warning("Invalid '%s' settings: '%s'", self.name, current_value)
            return None

        if self.slot_type == "charge":
            charge_discharge_settings.set_charge_current(self.slot_number, value)
        else:
            charge_discharge_settings.set_discharge_current(self.slot_number, value)

        value_str = charge_discharge_settings.to_value()

        _LOGGER.info("Set '%s' to %f (value: %s)", self.name, value, value_str)
        await self.coordinator.control(self.inverter_charge_discharge_settings.cid, value_str)

    def _update_attrs(self) -> None:
        self._attr_native_max_value = self.inverter_charge_discharge_settings.current_max_value

        if self.inverter_battery_max_charge_discharge_current is not None:
            battery_max_charge_discharge_current_str = self.coordinator.data.cids.get(
                self.inverter_battery_max_charge_discharge_current.cid
            )
            battery_max_charge_discharge_current = safe_get_float_value(battery_max_charge_discharge_current_str)

            if battery_max_charge_discharge_current is not None:
                parallel_battery_count = self.inverter_battery_max_charge_discharge_current.parallel_battery_count
                self._attr_native_max_value = battery_max_charge_discharge_current * parallel_battery_count

        current_value = self.coordinator.data.cids.get(self.inverter_charge_discharge_settings.cid)

        charge_discharge_settings = ChargeDischargeSettings.create(current_value)
        if charge_discharge_settings is None:
            _LOGGER.warning("Invalid '%s' settings: '%s'", self.name, current_value)
            self._attr_native_value = None
        elif self.slot_type == "charge":
            self._attr_native_value = charge_discharge_settings.get_charge_current(self.slot_number)
        else:
            self._attr_native_value = charge_discharge_settings.get_discharge_current(self.slot_number)


class BatteryCurrentV2(SolisCloudControlEntity, NumberEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: NumberEntityDescription,
        inverter_charge_discharge_slot: InverterChargeDischargeSlot,
        inverter_battery_max_charge_discharge_current: InverterBatteryMaxChargeCurrent
        | InverterBatteryMaxDischargeCurrent
        | None,
    ) -> None:
        super().__init__(coordinator, entity_description, inverter_charge_discharge_slot.current_cid)
        self._attr_native_min_value = inverter_charge_discharge_slot.current_min_value
        self._attr_native_max_value = inverter_charge_discharge_slot.current_max_value
        self._attr_native_step = inverter_charge_discharge_slot.current_step
        self._attr_device_class = NumberDeviceClass.CURRENT
        self._attr_native_unit_of_measurement = UnitOfElectricCurrent.AMPERE
        self._attr_mode = NumberMode.BOX

        self.inverter_charge_discharge_slot = inverter_charge_discharge_slot
        self.inverter_battery_max_charge_discharge_current = inverter_battery_max_charge_discharge_current

    async def async_set_native_value(self, value: float) -> None:
        value_str = str(int(round(value)))
        _LOGGER.info("Set '%s' to %f (value: %s)", self.name, value, value_str)
        await self.coordinator.control(self.inverter_charge_discharge_slot.current_cid, value_str)

    def _update_attrs(self) -> None:
        self._attr_native_max_value = self.inverter_charge_discharge_slot.current_max_value

        if self.inverter_battery_max_charge_discharge_current is not None:
            battery_max_charge_discharge_current_str = self.coordinator.data.cids.get(
                self.inverter_battery_max_charge_discharge_current.cid
            )
            battery_max_charge_discharge_current = safe_get_float_value(battery_max_charge_discharge_current_str)

            if battery_max_charge_discharge_current is not None:
                parallel_battery_count = self.inverter_battery_max_charge_discharge_current.parallel_battery_count
                self._attr_native_max_value = battery_max_charge_discharge_current * parallel_battery_count

        value_str = self.coordinator.data.cids.get(self.inverter_charge_discharge_slot.current_cid)
        self._attr_native_value = safe_get_float_value(value_str)


class BatterySocV2(SolisCloudControlEntity, NumberEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: NumberEntityDescription,
        inverter_charge_discharge_slot: InverterChargeDischargeSlot,
        inverter_battery_over_discharge_soc: InverterBatteryOverDischargeSOC | None,
        inverter_battery_max_charge_soc: InverterBatteryMaxChargeSOC | None,
    ) -> None:
        super().__init__(coordinator, entity_description, inverter_charge_discharge_slot.soc_cid)
        self._attr_native_min_value = inverter_charge_discharge_slot.soc_min_value
        self._attr_native_max_value = inverter_charge_discharge_slot.soc_max_value
        self._attr_native_step = inverter_charge_discharge_slot.soc_step
        self._attr_device_class = NumberDeviceClass.BATTERY
        self._attr_native_unit_of_measurement = PERCENTAGE
        self._attr_mode = NumberMode.BOX

        self.inverter_charge_discharge_slot = inverter_charge_discharge_slot
        self.inverter_battery_over_discharge_soc = inverter_battery_over_discharge_soc
        self.inverter_battery_max_charge_soc = inverter_battery_max_charge_soc

    async def async_set_native_value(self, value: float) -> None:
        value_str = str(int(round(value)))
        _LOGGER.info("Set '%s' to %f (value: %s)", self.name, value, value_str)
        await self.coordinator.control(self.inverter_charge_discharge_slot.soc_cid, value_str)

    def _update_attrs(self) -> None:
        battery_over_discharge = None
        if self.inverter_battery_over_discharge_soc is not None:
            battery_over_discharge_str = self.coordinator.data.cids.get(self.inverter_battery_over_discharge_soc.cid)
            battery_over_discharge = safe_get_float_value(battery_over_discharge_str)

        if battery_over_discharge is not None:
            self._attr_native_min_value = battery_over_discharge + 1
        else:
            self._attr_native_min_value = self.inverter_charge_discharge_slot.soc_min_value

        battery_max_charge = None
        if self.inverter_battery_max_charge_soc is not None:
            battery_max_charge_str = self.coordinator.data.cids.get(self.inverter_battery_max_charge_soc.cid)
            battery_max_charge = safe_get_float_value(battery_max_charge_str)

        if battery_max_charge is not None:
            self._attr_native_max_value = battery_max_charge
        else:
            self._attr_native_max_value = self.inverter_charge_discharge_slot.soc_max_value

        value_str = self.coordinator.data.cids.get(self.inverter_charge_discharge_slot.soc_cid)
        self._attr_native_value = safe_get_float_value(value_str)


class MaxOutputPower(SolisCloudControlEntity, NumberEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: NumberEntityDescription,
        inverter_max_output_power: InverterMaxOutputPower,
    ) -> None:
        super().__init__(coordinator, entity_description, inverter_max_output_power.cid)
        self.inverter_max_output_power = inverter_max_output_power

        self._attr_native_min_value = inverter_max_output_power.min_value
        self._attr_native_max_value = inverter_max_output_power.max_value
        self._attr_native_step = inverter_max_output_power.step
        self._attr_device_class = None
        self._attr_native_unit_of_measurement = PERCENTAGE
        self._attr_mode = NumberMode.BOX

    async def async_set_native_value(self, value: float) -> None:
        value_str = str(int(round(value)))
        _LOGGER.info("Set '%s' to %f (value: %s)", self.name, value, value_str)
        await self.coordinator.control(self.inverter_max_output_power.cid, value_str)

    def _update_attrs(self) -> None:
        value_str = self.coordinator.data.cids.get(self.inverter_max_output_power.cid)
        self._attr_native_value = safe_get_float_value(value_str)


class MaxExportPower(SolisCloudControlEntity, NumberEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: NumberEntityDescription,
        inverter_max_export_power: InverterMaxExportPower,
    ) -> None:
        super().__init__(coordinator, entity_description, inverter_max_export_power.cid)
        self.inverter_max_export_power = inverter_max_export_power

        self._attr_native_min_value = inverter_max_export_power.min_value
        self._attr_native_max_value = inverter_max_export_power.max_value
        self._attr_native_step = inverter_max_export_power.step
        self._attr_device_class = NumberDeviceClass.POWER
        self._attr_native_unit_of_measurement = UnitOfPower.WATT
        self._attr_mode = NumberMode.BOX

    async def async_set_native_value(self, value: float) -> None:
        value_str = str(int(round(value * self.inverter_max_export_power.scale)))
        _LOGGER.info("Set '%s' to %f (value: %s)", self.name, value, value_str)
        await self.coordinator.control(self.inverter_max_export_power.cid, value_str)

    def _update_attrs(self) -> None:
        value_str = self.coordinator.data.cids.get(self.inverter_max_export_power.cid)
        value = safe_get_float_value(value_str)
        self._attr_native_value = value / self.inverter_max_export_power.scale if value is not None else None


class ExportCalibration(SolisCloudControlEntity, NumberEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: NumberEntityDescription,
        inverter_export_calibration: InverterExportCalibration,
    ) -> None:
        super().__init__(coordinator, entity_description, inverter_export_calibration.cid)
        self.inverter_export_calibration = inverter_export_calibration

        self._attr_native_min_value = inverter_export_calibration.min_value
        self._attr_native_max_value = inverter_export_calibration.max_value
        self._attr_native_step = inverter_export_calibration.step
        self._attr_device_class = NumberDeviceClass.POWER
        self._attr_native_unit_of_measurement = UnitOfPower.WATT
        self._attr_mode = NumberMode.BOX

    async def async_set_native_value(self, value: float) -> None:
        value_str = str(int(round(value)))
        _LOGGER.info("Set '%s' to %f (value: %s)", self.name, value, value_str)
        await self.coordinator.control(self.inverter_export_calibration.cid, value_str)

    def _update_attrs(self) -> None:
        value_str = self.coordinator.data.cids.get(self.inverter_export_calibration.cid)
        self._attr_native_value = safe_get_float_value(value_str)


class PowerLimit(SolisCloudControlEntity, NumberEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: NumberEntityDescription,
        inverter_power_limit: InverterPowerLimit,
    ) -> None:
        super().__init__(coordinator, entity_description, inverter_power_limit.cid)
        self.inverter_power_limit = inverter_power_limit

        self._attr_native_min_value = inverter_power_limit.min_value
        self._attr_native_max_value = inverter_power_limit.max_value
        self._attr_native_step = inverter_power_limit.step
        self._attr_device_class = None
        self._attr_native_unit_of_measurement = PERCENTAGE
        self._attr_mode = NumberMode.BOX

    async def async_set_native_value(self, value: float) -> None:
        value_str = str(int(round(value)))
        _LOGGER.info("Set '%s' to %f (value: %s)", self.name, value, value_str)
        await self.coordinator.control(self.inverter_power_limit.cid, value_str)

    def _update_attrs(self) -> None:
        value_str = self.coordinator.data.cids.get(self.inverter_power_limit.cid)
        self._attr_native_value = safe_get_float_value(value_str)


class BatterySocNumber(SolisCloudControlEntity, NumberEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: NumberEntityDescription,
        inverter_battery_soc: InverterBatteryReserveSOC
        | InverterBatteryOverDischargeSOC
        | InverterBatteryForceChargeSOC
        | InverterBatteryRecoverySOC
        | InverterBatteryMaxChargeSOC
        | InverterPeakShavingBaselineSOC,
    ) -> None:
        super().__init__(coordinator, entity_description, inverter_battery_soc.cid)
        self._attr_native_min_value = inverter_battery_soc.min_value
        self._attr_native_max_value = inverter_battery_soc.max_value
        self._attr_native_step = inverter_battery_soc.step
        self._attr_device_class = NumberDeviceClass.BATTERY
        self._attr_native_unit_of_measurement = PERCENTAGE
        self._attr_mode = NumberMode.BOX

        self.inverter_battery_soc = inverter_battery_soc

    async def async_set_native_value(self, value: float) -> None:
        value_str = str(int(round(value)))
        _LOGGER.info("Set '%s' to %f (value: %s)", self.name, value, value_str)
        await self.coordinator.control(self.inverter_battery_soc.cid, value_str)

    def _update_attrs(self) -> None:
        value_str = self.coordinator.data.cids.get(self.inverter_battery_soc.cid)
        self._attr_native_value = safe_get_float_value(value_str)


class BatteryMaxCurrentNumber(SolisCloudControlEntity, NumberEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: NumberEntityDescription,
        inverter_battery_max_current: InverterBatteryMaxChargeCurrent | InverterBatteryMaxDischargeCurrent,
    ) -> None:
        super().__init__(coordinator, entity_description, inverter_battery_max_current.cid)
        self._attr_native_min_value = inverter_battery_max_current.min_value
        self._attr_native_max_value = inverter_battery_max_current.max_value
        self._attr_native_step = inverter_battery_max_current.step
        self._attr_device_class = NumberDeviceClass.CURRENT
        self._attr_native_unit_of_measurement = UnitOfElectricCurrent.AMPERE
        self._attr_mode = NumberMode.BOX

        self.inverter_battery_max_current = inverter_battery_max_current

    async def async_set_native_value(self, value: float) -> None:
        value_str = str(int(round(value)))
        _LOGGER.info("Set '%s' to %f (value: %s)", self.name, value, value_str)
        await self.coordinator.control(self.inverter_battery_max_current.cid, value_str)

    def _update_attrs(self) -> None:
        value_str = self.coordinator.data.cids.get(self.inverter_battery_max_current.cid)
        self._attr_native_value = safe_get_float_value(value_str)


class MpptScanIntervalNumber(SolisCloudControlEntity, NumberEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: NumberEntityDescription,
        inverter_mppt_scan_interval: InverterMpptScanInterval,
    ) -> None:
        super().__init__(coordinator, entity_description, inverter_mppt_scan_interval.cid)
        self.inverter_mppt_scan_interval = inverter_mppt_scan_interval

        self._attr_native_min_value = inverter_mppt_scan_interval.min_value
        self._attr_native_max_value = inverter_mppt_scan_interval.max_value
        self._attr_native_step = inverter_mppt_scan_interval.step
        self._attr_device_class = NumberDeviceClass.DURATION
        self._attr_native_unit_of_measurement = UnitOfTime.SECONDS
        self._attr_mode = NumberMode.BOX

    async def async_set_native_value(self, value: float) -> None:
        value_str = str(int(round(value)))
        _LOGGER.info("Set '%s' to %f (value: %s)", self.name, value, value_str)
        await self.coordinator.control(self.inverter_mppt_scan_interval.cid, value_str)

    def _update_attrs(self) -> None:
        value_str = self.coordinator.data.cids.get(self.inverter_mppt_scan_interval.cid)
        self._attr_native_value = safe_get_float_value(value_str)


class PeakShavingMaxUsableGridPower(SolisCloudControlEntity, NumberEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: NumberEntityDescription,
        inverter_peak_shaving_max_usable_grid_power: InverterPeakShavingMaxUsableGridPower,
    ) -> None:
        super().__init__(coordinator, entity_description, inverter_peak_shaving_max_usable_grid_power.cid)
        self.inverter_peak_shaving_max_usable_grid_power = inverter_peak_shaving_max_usable_grid_power

        self._attr_native_min_value = inverter_peak_shaving_max_usable_grid_power.min_value
        self._attr_native_max_value = inverter_peak_shaving_max_usable_grid_power.max_value
        self._attr_native_step = inverter_peak_shaving_max_usable_grid_power.step
        self._attr_device_class = NumberDeviceClass.POWER
        self._attr_native_unit_of_measurement = UnitOfPower.WATT
        self._attr_mode = NumberMode.BOX

    async def async_set_native_value(self, value: float) -> None:
        value_str = str(int(round(value)))
        _LOGGER.info("Set '%s' to %f (value: %s)", self.name, value, value_str)
        await self.coordinator.control(self.inverter_peak_shaving_max_usable_grid_power.cid, value_str)

    def _update_attrs(self) -> None:
        value_str = self.coordinator.data.cids.get(self.inverter_peak_shaving_max_usable_grid_power.cid)
        self._attr_native_value = safe_get_float_value(value_str)


class GridPeakShavingPower(SolisCloudControlEntity, NumberEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: NumberEntityDescription,
        inverter_grid_peak_shaving_power: InverterGridPeakShavingPower,
    ) -> None:
        super().__init__(coordinator, entity_description, inverter_grid_peak_shaving_power.cid)
        self.inverter_grid_peak_shaving_power = inverter_grid_peak_shaving_power

        self._attr_native_min_value = inverter_grid_peak_shaving_power.min_value
        self._attr_native_max_value = inverter_grid_peak_shaving_power.max_value
        self._attr_native_step = inverter_grid_peak_shaving_power.step
        self._attr_device_class = NumberDeviceClass.POWER
        self._attr_native_unit_of_measurement = UnitOfPower.WATT
        self._attr_mode = NumberMode.BOX

    async def async_set_native_value(self, value: float) -> None:
        value_str = str(int(round(value)))
        _LOGGER.info("Set '%s' to %f (value: %s)", self.name, value, value_str)
        await self.coordinator.control(self.inverter_grid_peak_shaving_power.cid, value_str)

    def _update_attrs(self) -> None:
        value_str = self.coordinator.data.cids.get(self.inverter_grid_peak_shaving_power.cid)
        self._attr_native_value = safe_get_float_value(value_str)


class RemoteDispatchFailsafe(RemoteDispatchEntity, NumberEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: NumberEntityDescription,
        inverter_remote_dispatch_failsafe: InverterRemoteDispatchFailsafe,
    ) -> None:
        super().__init__(coordinator, entity_description)

        self._attr_native_min_value = inverter_remote_dispatch_failsafe.min_value
        self._attr_native_max_value = inverter_remote_dispatch_failsafe.max_value
        self._attr_native_step = inverter_remote_dispatch_failsafe.step
        self._attr_device_class = NumberDeviceClass.DURATION
        self._attr_native_unit_of_measurement = UnitOfTime.MINUTES
        self._attr_mode = NumberMode.BOX

    async def async_set_native_value(self, value: float) -> None:
        minutes = int(round(value))
        _LOGGER.info("Set '%s' to %s minutes", self.name, minutes)
        await self.coordinator.async_update_dispatch(self.dispatch.with_failsafe_minutes(minutes))

    def _update_attrs(self) -> None:
        self._attr_native_value = self.dispatch.settings.failsafe_minutes


class RemoteDispatchPowerLimit(RemoteDispatchEntity, NumberEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: NumberEntityDescription,
        inverter_remote_dispatch_power_limit: InverterRemoteDispatchPowerLimit,
        limit_type: Literal["import", "export"],
    ) -> None:
        super().__init__(coordinator, entity_description)
        self.limit_type = limit_type

        self._attr_native_min_value = inverter_remote_dispatch_power_limit.min_value
        self._attr_native_max_value = inverter_remote_dispatch_power_limit.max_value
        self._attr_native_step = inverter_remote_dispatch_power_limit.step
        self._attr_device_class = NumberDeviceClass.POWER
        self._attr_native_unit_of_measurement = UnitOfPower.WATT
        self._attr_mode = NumberMode.BOX

    async def async_set_native_value(self, value: float) -> None:
        watts = int(round(value))
        _LOGGER.info("Set '%s' to %s W", self.name, watts)
        if self.limit_type == "import":
            updated = self.dispatch.with_import_limit_watts(watts)
        else:
            updated = self.dispatch.with_export_limit_watts(watts)
        await self.coordinator.async_update_dispatch(updated)

    def _update_attrs(self) -> None:
        settings = self.dispatch.settings
        limit = settings.import_limit if self.limit_type == "import" else settings.export_limit
        self._attr_native_value = limit.watts


class RemoteDispatchPower(RemoteDispatchEntity, NumberEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: NumberEntityDescription,
        inverter_remote_dispatch_command: InverterRemoteDispatchCommand,
    ) -> None:
        super().__init__(coordinator, entity_description)

        self._attr_native_min_value = -inverter_remote_dispatch_command.max_power
        self._attr_native_max_value = inverter_remote_dispatch_command.max_power
        self._attr_native_step = inverter_remote_dispatch_command.power_step
        self._attr_device_class = NumberDeviceClass.POWER
        self._attr_native_unit_of_measurement = UnitOfPower.WATT
        self._attr_mode = NumberMode.BOX

    async def async_set_native_value(self, value: float) -> None:
        watts = int(round(value))
        _LOGGER.info("Set '%s' to %s W", self.name, watts)
        await self.coordinator.async_update_dispatch(
            self.dispatch.with_realtime(replace(self.dispatch.realtime, power_w=watts))
        )

    def _update_attrs(self) -> None:
        self._attr_native_value = self.dispatch.realtime.power_w


class RemoteDispatchSocLimit(RemoteDispatchEntity, NumberEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: NumberEntityDescription,
        inverter_remote_dispatch_command: InverterRemoteDispatchCommand,
        limit_type: Literal["min", "max"],
    ) -> None:
        super().__init__(coordinator, entity_description)
        self.limit_type = limit_type

        self._attr_native_min_value = inverter_remote_dispatch_command.soc_min_value
        self._attr_native_max_value = inverter_remote_dispatch_command.soc_max_value
        self._attr_native_step = inverter_remote_dispatch_command.soc_step
        self._attr_device_class = NumberDeviceClass.BATTERY
        self._attr_native_unit_of_measurement = PERCENTAGE
        self._attr_mode = NumberMode.BOX

    async def async_set_native_value(self, value: float) -> None:
        percent = int(round(value))
        _LOGGER.info("Set '%s' to %s%%", self.name, percent)
        if self.limit_type == "min":
            command = replace(self.dispatch.realtime, soc_min_pct=percent)
        else:
            command = replace(self.dispatch.realtime, soc_max_pct=percent)
        await self.coordinator.async_update_dispatch(self.dispatch.with_realtime(command))

    def _update_attrs(self) -> None:
        realtime = self.dispatch.realtime
        self._attr_native_value = realtime.soc_min_pct if self.limit_type == "min" else realtime.soc_max_pct


class RemoteDispatchReserveSoc(RemoteDispatchEntity, NumberEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: NumberEntityDescription,
        inverter_remote_dispatch_command: InverterRemoteDispatchCommand,
    ) -> None:
        super().__init__(coordinator, entity_description)

        self._attr_native_min_value = inverter_remote_dispatch_command.soc_min_value
        self._attr_native_step = inverter_remote_dispatch_command.soc_step
        self._attr_device_class = NumberDeviceClass.BATTERY
        self._attr_native_unit_of_measurement = PERCENTAGE
        self._attr_mode = NumberMode.BOX

    async def async_set_native_value(self, value: float) -> None:
        percent = int(round(value))
        _LOGGER.info("Set '%s' to %s%%", self.name, percent)
        await self.coordinator.async_update_dispatch(
            self.dispatch.with_realtime(replace(self.dispatch.realtime, reserve_soc_pct=percent))
        )

    def _update_attrs(self) -> None:
        realtime = self.dispatch.realtime
        # The domain rejects a reserve above the SOC ceiling, so advertise the same bound here.
        self._attr_native_max_value = realtime.soc_max_pct
        self._attr_native_value = realtime.reserve_soc_pct


class RemoteDispatchPvLimit(RemoteDispatchEntity, NumberEntity):
    def __init__(
        self,
        coordinator: SolisCloudControlCoordinator,
        entity_description: NumberEntityDescription,
        inverter_remote_dispatch_command: InverterRemoteDispatchCommand,
    ) -> None:
        super().__init__(coordinator, entity_description)

        self._attr_native_min_value = inverter_remote_dispatch_command.pv_limit_min_value
        self._attr_native_max_value = inverter_remote_dispatch_command.pv_limit_max_value
        self._attr_native_step = inverter_remote_dispatch_command.pv_limit_step
        self._attr_native_unit_of_measurement = PERCENTAGE
        self._attr_mode = NumberMode.BOX

    async def async_set_native_value(self, value: float) -> None:
        percent = round(value, 2)
        _LOGGER.info("Set '%s' to %s%%", self.name, percent)
        await self.coordinator.async_update_dispatch(
            self.dispatch.with_realtime(replace(self.dispatch.realtime, pv_limit_pct=percent))
        )

    def _update_attrs(self) -> None:
        self._attr_native_value = self.dispatch.realtime.pv_limit_pct
