from dataclasses import dataclass, field
from typing import ClassVar

from custom_components.solis_cloud_control.utils.modbus import to_u16
from custom_components.solis_cloud_control.utils.safe_converters import (
    safe_convert_power_to_watts,
    safe_get_float_value,
)


@dataclass(frozen=True)
class InverterInfo:
    ENERGY_STORAGE_CONTROL_DISABLED: ClassVar[str] = "0"
    TOU_V2_MODE: ClassVar[str] = "43605"  # 0xAA55
    REMOTE_DISPATCH_CAPABLE: ClassVar[int] = 0xAA55
    REMOTE_DISPATCH_VERSION_DEFAULT: ClassVar[int] = 0
    MAX_EXPORT_POWER_DEFAULT: ClassVar[float] = 1_000_000
    MAX_EXPORT_POWER_STEP_DEFAULT: ClassVar[float] = 100
    MAX_EXPORT_POWER_SCALE_DEFAULT: ClassVar[float] = 1.0
    POWER_LIMIT_DEFAULT: ClassVar[float] = 110.0
    PARALLEL_INVERTER_COUNT_DEFAULT: ClassVar[int] = 1
    PARALLEL_BATTERY_COUNT_DEFAULT: ClassVar[int] = 1
    MAX_BATTERY_CURRENT_DEFAULT: ClassVar[float] = 1_000.0
    MAX_BATTERY_CURRENT_STEP_DEFAULT: ClassVar[float] = 1.0

    serial_number: str
    model: str | None
    version: str | None
    machine: str | None
    energy_storage_control: str | None
    smart_support: str | None
    generator_support: str | None
    collector_model: str | None
    power: str | None
    power_unit: str | None
    parallel_number: str | None
    parallel_battery: str | None
    tou_v2_mode: str | None = None
    remote_dispatch: list[int] | None = None

    @property
    def is_string_inverter(self) -> bool:
        return (
            self.energy_storage_control is not None
            and self.energy_storage_control == self.ENERGY_STORAGE_CONTROL_DISABLED
        )

    @property
    def is_tou_v2_enabled(self) -> bool:
        return self.tou_v2_mode is not None and self.tou_v2_mode == self.TOU_V2_MODE

    @property
    def is_remote_dispatch_enabled(self) -> bool:
        return (
            self.remote_dispatch is not None
            and len(self.remote_dispatch) >= 2
            and to_u16(self.remote_dispatch[0]) == self.REMOTE_DISPATCH_CAPABLE
        )

    @property
    def remote_dispatch_version(self) -> int:
        if self.is_remote_dispatch_enabled:
            assert self.remote_dispatch is not None
            return to_u16(self.remote_dispatch[1])
        return self.REMOTE_DISPATCH_VERSION_DEFAULT

    @property
    def max_export_power(self) -> float:
        power = safe_convert_power_to_watts(self.power, self.power_unit)
        if power is not None:
            return power * self.parallel_inverter_count
        else:
            return self.MAX_EXPORT_POWER_DEFAULT

    @property
    def max_export_power_scale(self) -> float:
        if self.model and self.model.lower() in [
            "3105",
            "3126",
            "3173",
            "3315",
            "3316",
            "3331",
            "3332",
            "4104",
            "5305",
        ]:
            return 0.01
        else:
            return self.MAX_EXPORT_POWER_SCALE_DEFAULT

    @property
    def parallel_inverter_count(self) -> int:
        parallel_inverter_count = safe_get_float_value(self.parallel_number)
        if parallel_inverter_count is None or not parallel_inverter_count.is_integer() or parallel_inverter_count < 1:
            return self.PARALLEL_INVERTER_COUNT_DEFAULT
        else:
            return int(parallel_inverter_count)

    @property
    def parallel_battery_count(self) -> int:
        parallel_battery_count = safe_get_float_value(self.parallel_battery)
        if parallel_battery_count is None or not parallel_battery_count.is_integer() or parallel_battery_count < 0:
            return self.PARALLEL_BATTERY_COUNT_DEFAULT
        else:
            return int(parallel_battery_count) + 1


@dataclass(frozen=True)
class InverterOnOff:
    on_cid: int = 52
    off_cid: int = 54
    on_value: str = "190"
    off_value: str = "222"

    def is_valid_value(self, value: str | None) -> bool:
        return value in (self.on_value, self.off_value)


@dataclass(frozen=True)
class InverterTime:
    cid: int = 56


@dataclass(frozen=True)
class InverterStorageMode:
    cid: int = 636


@dataclass(frozen=True)
class InverterChargeDischargeSettings:
    SLOTS_COUNT: ClassVar[int] = 3

    cid: int = 103
    current_min_value: float = 0
    current_max_value: float = 1_000
    current_step: float = 1


@dataclass(frozen=True)
class InverterChargeDischargeSlot:
    switch_cid: int
    time_cid: int
    current_cid: int
    soc_cid: int
    current_min_value: float = 0
    current_max_value: float = 1_000
    current_step: float = 1
    soc_min_value: float = 0
    soc_max_value: float = 100
    soc_step: float = 1

    @property
    def all_cids(self) -> list[int]:
        return [
            self.switch_cid,
            self.time_cid,
            self.current_cid,
            self.soc_cid,
        ]


@dataclass(frozen=True)
class InverterChargeDischargeSlots:
    SLOTS_COUNT: ClassVar[int] = 6

    charge_slot1: InverterChargeDischargeSlot = field(
        default_factory=lambda: InverterChargeDischargeSlot(
            switch_cid=5916,
            time_cid=5946,
            current_cid=5948,
            soc_cid=5928,
        )
    )

    charge_slot2: InverterChargeDischargeSlot = field(
        default_factory=lambda: InverterChargeDischargeSlot(
            switch_cid=5917,
            time_cid=5949,
            current_cid=5951,
            soc_cid=5929,
        )
    )

    charge_slot3: InverterChargeDischargeSlot = field(
        default_factory=lambda: InverterChargeDischargeSlot(
            switch_cid=5918,
            time_cid=5952,
            current_cid=5954,
            soc_cid=5930,
        )
    )
    charge_slot4: InverterChargeDischargeSlot = field(
        default_factory=lambda: InverterChargeDischargeSlot(
            switch_cid=5919,
            time_cid=5955,
            current_cid=5957,
            soc_cid=5931,
        )
    )
    charge_slot5: InverterChargeDischargeSlot = field(
        default_factory=lambda: InverterChargeDischargeSlot(
            switch_cid=5920,
            time_cid=5958,
            current_cid=5960,
            soc_cid=5932,
        )
    )
    charge_slot6: InverterChargeDischargeSlot = field(
        default_factory=lambda: InverterChargeDischargeSlot(
            switch_cid=5921,
            time_cid=5961,
            current_cid=5963,
            soc_cid=5933,
        )
    )

    discharge_slot1: InverterChargeDischargeSlot = field(
        default_factory=lambda: InverterChargeDischargeSlot(
            switch_cid=5922,
            time_cid=5964,
            current_cid=5967,
            soc_cid=5965,
        )
    )

    discharge_slot2: InverterChargeDischargeSlot = field(
        default_factory=lambda: InverterChargeDischargeSlot(
            switch_cid=5923,
            time_cid=5968,
            current_cid=5971,
            soc_cid=5969,
        )
    )
    discharge_slot3: InverterChargeDischargeSlot = field(
        default_factory=lambda: InverterChargeDischargeSlot(
            switch_cid=5924,
            time_cid=5972,
            current_cid=5975,
            soc_cid=5973,
        )
    )
    discharge_slot4: InverterChargeDischargeSlot = field(
        default_factory=lambda: InverterChargeDischargeSlot(
            switch_cid=5925,
            time_cid=5976,
            current_cid=5979,
            soc_cid=5977,
        )
    )
    discharge_slot5: InverterChargeDischargeSlot = field(
        default_factory=lambda: InverterChargeDischargeSlot(
            switch_cid=5926,
            time_cid=5980,
            current_cid=5983,
            soc_cid=5981,
        )
    )
    discharge_slot6: InverterChargeDischargeSlot = field(
        default_factory=lambda: InverterChargeDischargeSlot(
            switch_cid=5927,
            time_cid=5987,
            current_cid=5986,
            soc_cid=5984,
        )
    )

    bit_charge_slot1: int = 0
    bit_charge_slot2: int = 1
    bit_charge_slot3: int = 2
    bit_charge_slot4: int = 3
    bit_charge_slot5: int = 4
    bit_charge_slot6: int = 5
    bit_discharge_slot1: int = 6
    bit_discharge_slot2: int = 7
    bit_discharge_slot3: int = 8
    bit_discharge_slot4: int = 9
    bit_discharge_slot5: int = 10
    bit_discharge_slot6: int = 11

    @property
    def all_cids(self) -> list[int]:
        cids = []

        for slot in [
            self.charge_slot1,
            self.charge_slot2,
            self.charge_slot3,
            self.charge_slot4,
            self.charge_slot5,
            self.charge_slot6,
            self.discharge_slot1,
            self.discharge_slot2,
            self.discharge_slot3,
            self.discharge_slot4,
            self.discharge_slot5,
            self.discharge_slot6,
        ]:
            cids.extend(slot.all_cids)
        return cids

    def get_charge_slot(self, slot_number: int) -> InverterChargeDischargeSlot:
        if slot_number == 1:
            return self.charge_slot1
        elif slot_number == 2:
            return self.charge_slot2
        elif slot_number == 3:
            return self.charge_slot3
        elif slot_number == 4:
            return self.charge_slot4
        elif slot_number == 5:
            return self.charge_slot5
        elif slot_number == 6:
            return self.charge_slot6
        else:
            raise ValueError(f"Invalid charge slot number: {slot_number}")

    def get_discharge_slot(self, slot_number: int) -> InverterChargeDischargeSlot:
        if slot_number == 1:
            return self.discharge_slot1
        elif slot_number == 2:
            return self.discharge_slot2
        elif slot_number == 3:
            return self.discharge_slot3
        elif slot_number == 4:
            return self.discharge_slot4
        elif slot_number == 5:
            return self.discharge_slot5
        elif slot_number == 6:
            return self.discharge_slot6
        else:
            raise ValueError(f"Invalid discharge slot number: {slot_number}")


@dataclass(frozen=True)
class InverterMaxOutputPower:
    cid: int = 376
    min_value: float = 0
    max_value: float = 100
    step: float = 1


@dataclass(frozen=True)
class InverterMaxExportPower:
    cid: int = 499
    min_value: float = 0
    max_value: float = InverterInfo.MAX_EXPORT_POWER_DEFAULT
    step: float = InverterInfo.MAX_EXPORT_POWER_STEP_DEFAULT
    scale: float = InverterInfo.MAX_EXPORT_POWER_SCALE_DEFAULT


@dataclass(frozen=True)
class InverterPowerLimit:
    cid: int = 15
    min_value: float = 0
    max_value: float = InverterInfo.POWER_LIMIT_DEFAULT
    step: float = 1


@dataclass(frozen=True)
class InverterAllowExport:
    cid: int = 6962
    on_value: str = "80"
    off_value: str = "88"


@dataclass(frozen=True)
class InverterExportCalibration:
    cid: int = 6968
    min_value: float = -1000
    max_value: float = 1000
    step: float = 1


@dataclass(frozen=True)
class InverterBatteryReserveSOC:
    cid: int = 157
    min_value: float = 0
    max_value: float = 100
    step: float = 1


@dataclass(frozen=True)
class InverterBatteryOverDischargeSOC:
    cid: int = 158
    min_value: float = 0
    max_value: float = 100
    step: float = 1


@dataclass(frozen=True)
class InverterBatteryForceChargeSOC:
    cid: int = 160
    min_value: float = 0
    max_value: float = 100
    step: float = 1


@dataclass(frozen=True)
class InverterBatteryRecoverySOC:
    cid: int = 7229
    min_value: float = 0
    max_value: float = 100
    step: float = 1


@dataclass(frozen=True)
class InverterBatteryMaxChargeSOC:
    cid: int = 7963
    min_value: float = 0
    max_value: float = 100
    step: float = 1


@dataclass(frozen=True)
class InverterBatteryMaxChargeCurrent:
    cid: int = 7224
    min_value: float = 0
    max_value: float = InverterInfo.MAX_BATTERY_CURRENT_DEFAULT
    step: float = InverterInfo.MAX_BATTERY_CURRENT_STEP_DEFAULT
    parallel_battery_count: int = InverterInfo.PARALLEL_BATTERY_COUNT_DEFAULT


@dataclass(frozen=True)
class InverterBatteryMaxDischargeCurrent:
    cid: int = 7226
    min_value: float = 0
    max_value: float = InverterInfo.MAX_BATTERY_CURRENT_DEFAULT
    step: float = InverterInfo.MAX_BATTERY_CURRENT_STEP_DEFAULT
    parallel_battery_count: int = InverterInfo.PARALLEL_BATTERY_COUNT_DEFAULT


@dataclass(frozen=True)
class InverterMpptScanInterval:
    cid: int = 4755
    min_value: float = 600
    max_value: float = 10800
    step: float = 1


@dataclass(frozen=True)
class InverterMpptScanning:
    cid: int = 4754
    on_value: str = "1"
    off_value: str = "0"


@dataclass(frozen=True)
class InverterPeakShavingMaxUsableGridPower:
    cid: int = 4678
    min_value: float = 0
    max_value: float = 10_000
    step: float = 1


@dataclass(frozen=True)
class InverterPeakShavingBaselineSOC:
    cid: int = 4679
    min_value: float = 10
    max_value: float = 100
    step: float = 1


@dataclass(frozen=True)
class InverterGridPeakShaving:
    cid: int = 6969
    on_value: str = "1"
    off_value: str = "0"


@dataclass(frozen=True)
class InverterGridPeakShavingPower:
    cid: int = 6970
    min_value: float = 0
    max_value: float = 64_000
    step: float = 1


@dataclass(frozen=True)
class InverterRemoteDispatchMaster:
    """Presence enables the Remote Dispatch master switch."""


@dataclass(frozen=True)
class InverterRemoteDispatchFailsafe:
    min_value: int = 1
    max_value: int = 1440
    step: int = 1


@dataclass(frozen=True)
class InverterRemoteDispatchPowerLimit:
    min_value: int = 0
    max_value: int = 6_553_400
    step: int = 100


@dataclass(frozen=True)
class InverterRemoteDispatchRange:
    min_value: float
    max_value: float
    step: float


@dataclass(frozen=True)
class InverterRemoteDispatchFunctions:
    pv_shutdown: bool = True
    digital_output: bool = True
    allow_grid_charge: bool = True
    off_grid_battery_standby: bool = True
    battery_reserve: bool = False
    disable_discharge: bool = False
    demand_control: bool = False
    pv_limit: bool = False


@dataclass(frozen=True)
class InverterRemoteDispatchCommandConfig:
    power: InverterRemoteDispatchRange
    soc: InverterRemoteDispatchRange
    reserve_soc: InverterRemoteDispatchRange | None = None
    pv_limit: InverterRemoteDispatchRange | None = None
    functions: InverterRemoteDispatchFunctions = field(default_factory=InverterRemoteDispatchFunctions)


@dataclass(frozen=True)
class InverterRemoteDispatchCommand:
    """Remote Dispatch command configuration; the domain owns the register layout."""

    config: InverterRemoteDispatchCommandConfig | None = None


@dataclass(frozen=True)
class InverterRemoteDispatchPeriod:
    number: int = 1
    config: InverterRemoteDispatchCommandConfig | None = None


@dataclass(frozen=True)
class InverterRemoteDispatchPeriods:
    config: InverterRemoteDispatchCommandConfig | None = None

    @property
    def periods(self) -> tuple[InverterRemoteDispatchPeriod, ...]:
        return (
            InverterRemoteDispatchPeriod(number=1, config=self.config),
            InverterRemoteDispatchPeriod(number=2, config=self.config),
            InverterRemoteDispatchPeriod(number=3, config=self.config),
            InverterRemoteDispatchPeriod(number=4, config=self.config),
            InverterRemoteDispatchPeriod(number=5, config=self.config),
            InverterRemoteDispatchPeriod(number=6, config=self.config),
        )


@dataclass(frozen=True)
class Inverter:
    info: InverterInfo
    on_off: InverterOnOff | None = None
    time: InverterTime | None = None
    storage_mode: InverterStorageMode | None = None
    charge_discharge_settings: InverterChargeDischargeSettings | None = None
    charge_discharge_slots: InverterChargeDischargeSlots | None = None
    max_output_power: InverterMaxOutputPower | None = None
    max_export_power: InverterMaxExportPower | None = None
    export_calibration: InverterExportCalibration | None = None
    power_limit: InverterPowerLimit | None = None
    allow_export: InverterAllowExport | None = None
    battery_reserve_soc: InverterBatteryReserveSOC | None = None
    battery_over_discharge_soc: InverterBatteryOverDischargeSOC | None = None
    battery_force_charge_soc: InverterBatteryForceChargeSOC | None = None
    battery_recovery_soc: InverterBatteryRecoverySOC | None = None
    battery_max_charge_soc: InverterBatteryMaxChargeSOC | None = None
    battery_max_charge_current: InverterBatteryMaxChargeCurrent | None = None
    battery_max_discharge_current: InverterBatteryMaxDischargeCurrent | None = None
    mppt_scan_interval: InverterMpptScanInterval | None = None
    mppt_scanning: InverterMpptScanning | None = None
    peak_shaving_max_usable_grid_power: InverterPeakShavingMaxUsableGridPower | None = None
    peak_shaving_baseline_soc: InverterPeakShavingBaselineSOC | None = None
    grid_peak_shaving: InverterGridPeakShaving | None = None
    grid_peak_shaving_power: InverterGridPeakShavingPower | None = None
    remote_dispatch_master: InverterRemoteDispatchMaster | None = None
    remote_dispatch_failsafe: InverterRemoteDispatchFailsafe | None = None
    remote_dispatch_import_limit: InverterRemoteDispatchPowerLimit | None = None
    remote_dispatch_export_limit: InverterRemoteDispatchPowerLimit | None = None
    remote_dispatch_realtime: InverterRemoteDispatchCommand | None = None
    remote_dispatch_periods: InverterRemoteDispatchPeriods | None = None
