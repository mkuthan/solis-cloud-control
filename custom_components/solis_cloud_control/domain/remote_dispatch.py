"""Remote Dispatch values and the Solis holding-register layout."""

from dataclasses import asdict, dataclass, field, replace
from datetime import time
from enum import StrEnum
from typing import TYPE_CHECKING, ClassVar

from custom_components.solis_cloud_control.utils import modbus

if TYPE_CHECKING:
    from collections.abc import Sequence


# Solis hybrid protocol Ver3.5, §6.2.1.
HOLDING_START = 44100
HOLDING_COUNT = 100


class DispatchMode(StrEnum):
    BATTERY_HOLD = "battery_hold"
    BATTERY_POWER = "battery_power"
    GRID_POWER = "grid_power"
    GRID_PORT_POWER = "grid_port_power"
    SELF_CONSUMPTION = "self_consumption"
    FEED_IN_PRIORITY = "feed_in_priority"


@dataclass(frozen=True)
class DispatchPowerLimit:
    _DEFAULT: ClassVar[int] = 0xFFFF
    _STEP_W: ClassVar[int] = 100

    enabled: bool
    watts: int | None  # None means the inverter's default

    @classmethod
    def _decode(cls, enabled: bool, word: int) -> DispatchPowerLimit:
        return cls(enabled, None if word == cls._DEFAULT else word * cls._STEP_W)

    def _encode_watts(self) -> int:
        if self.watts is None:
            return self._DEFAULT
        maximum = (self._DEFAULT - 1) * self._STEP_W
        if type(self.watts) is not int or not 0 <= self.watts <= maximum or self.watts % self._STEP_W:
            raise ValueError(f"Power limit must be 0 to {maximum} W in {self._STEP_W} W steps")
        return self.watts // self._STEP_W


@dataclass(frozen=True)
class DispatchSettings:
    _MASTER_WORD: ClassVar[int] = 0
    _FAILSAFE_WORD: ClassVar[int] = 1
    _LIMIT_SWITCHES_WORD: ClassVar[int] = 2
    _IMPORT_ENABLED: ClassVar[int] = 1 << 0
    _EXPORT_ENABLED: ClassVar[int] = 1 << 1

    enabled: bool | None
    failsafe_minutes: int
    import_limit: DispatchPowerLimit
    export_limit: DispatchPowerLimit

    @classmethod
    def _decode(cls, words: Sequence[int]) -> DispatchSettings:
        master, failsafe, switches, import_limit, export_limit = words
        return cls(
            enabled=bool(master) if master in (0, 1) else None,
            failsafe_minutes=failsafe,
            import_limit=DispatchPowerLimit._decode(bool(switches & cls._IMPORT_ENABLED), import_limit),
            export_limit=DispatchPowerLimit._decode(bool(switches & cls._EXPORT_ENABLED), export_limit),
        )

    def _encode_edit(self, before: DispatchSettings, words: list[int]) -> list[int]:
        if before.enabled is not self.enabled:
            raise ValueError("Use the start or stop operation to change the master switch")

        failsafe_changed = before.failsafe_minutes != self.failsafe_minutes
        if failsafe_changed or type(self.failsafe_minutes) is not int or (self.enabled and self != before):
            self._validate_failsafe()
            words[self._FAILSAFE_WORD] = self.failsafe_minutes

        for index, flag, old, new in (
            (3, self._IMPORT_ENABLED, before.import_limit, self.import_limit),
            (4, self._EXPORT_ENABLED, before.export_limit, self.export_limit),
        ):
            if old.enabled is not new.enabled:
                if not isinstance(new.enabled, bool):
                    raise ValueError("Power limit switch must be on or off")
                switches = words[self._LIMIT_SWITCHES_WORD]
                words[self._LIMIT_SWITCHES_WORD] = switches | flag if new.enabled else switches & ~flag
            if old.watts != new.watts or (new.watts is not None and type(new.watts) is not int):
                words[index] = new._encode_watts()
        return words

    def _validate_failsafe(self) -> None:
        if type(self.failsafe_minutes) is not int or not 1 <= self.failsafe_minutes <= 1440:
            raise ValueError("Dispatch failsafe must be 1 to 1440 whole minutes")


@dataclass(frozen=True)
class DispatchFunctions:
    """None means no valid directive is reported, or the feature is unsupported."""

    pv_shutdown: bool | None = None
    digital_output_closed: bool | None = None
    allow_grid_charge: bool | None = None
    off_grid_battery_standby: bool | None = None
    battery_reserve_enabled: bool | None = None
    disable_discharge: bool | None = None
    demand_control_enabled: bool | None = None
    pv_limit_enabled: bool | None = None

    @classmethod
    def _decode(cls, word: int, version: int) -> DispatchFunctions:
        def directive(shift: int, true_code: int = 2) -> bool | None:
            code = (word >> shift) & 0b11
            return code == true_code if code in (1, 2) else None

        supports_v2_directives = version >= 2
        return cls(
            pv_shutdown=directive(0),
            digital_output_closed=directive(2),
            allow_grid_charge=directive(4, true_code=1),
            off_grid_battery_standby=directive(6),
            battery_reserve_enabled=directive(8) if supports_v2_directives else None,
            disable_discharge=directive(10) if supports_v2_directives else None,
            demand_control_enabled=directive(12) if supports_v2_directives else None,
            pv_limit_enabled=directive(14) if version >= 3 else None,
        )

    def _encode_edit(self, before: DispatchFunctions, word: int, version: int) -> int:
        supports_v2_directives = version >= 2
        for shift, old, new, supported in (
            (0, before.pv_shutdown, self.pv_shutdown, True),
            (2, before.digital_output_closed, self.digital_output_closed, True),
            (4, before.allow_grid_charge, self.allow_grid_charge, True),
            (6, before.off_grid_battery_standby, self.off_grid_battery_standby, True),
            (8, before.battery_reserve_enabled, self.battery_reserve_enabled, supports_v2_directives),
            (10, before.disable_discharge, self.disable_discharge, supports_v2_directives),
            (12, before.demand_control_enabled, self.demand_control_enabled, supports_v2_directives),
            (14, before.pv_limit_enabled, self.pv_limit_enabled, version >= 3),
        ):
            if old is new:
                continue
            if not supported:
                raise ValueError("Dispatch function is not supported by this inverter version")
            if not isinstance(new, bool):
                # Codes 0 and 3 are ignored by the inverter, not a way to clear a switch.
                raise ValueError("Set the dispatch function explicitly to on or off")
            # Grid charging uses the opposite polarity from the other directives.
            true_code = 1 if shift == 4 else 2
            code = true_code if new else 3 - true_code
            word = (word & ~(0b11 << shift)) | (code << shift)
        return word


@dataclass(frozen=True)
class DispatchCommand:
    _MODES: ClassVar[dict[int, DispatchMode]] = {
        1: DispatchMode.BATTERY_HOLD,
        2: DispatchMode.BATTERY_POWER,
        3: DispatchMode.GRID_POWER,
        4: DispatchMode.GRID_PORT_POWER,
        5: DispatchMode.SELF_CONSUMPTION,
        6: DispatchMode.FEED_IN_PRIORITY,
    }
    _MODE_CODES: ClassVar[dict[DispatchMode, int]] = {mode: code for code, mode in _MODES.items()}
    _POWER_STEP_W: ClassVar[int] = 10
    _PV_STEPS_PER_PERCENT: ClassVar[int] = 100

    mode: DispatchMode | None
    power_w: int = 0  # Positive watts charge the battery or export; negative watts discharge or import
    functions: DispatchFunctions = DispatchFunctions()
    soc_min_pct: int = 0
    soc_max_pct: int = 100
    reserve_soc_pct: int | None = None
    pv_limit_pct: float | None = None

    _WORD_COUNTS: ClassVar[dict[int, int]] = {1: 6, 2: 7, 3: 8}

    @classmethod
    def _supports_mode(cls, mode: DispatchMode | None, version: int) -> bool:
        return isinstance(mode, DispatchMode) and (version >= 2 or cls._MODE_CODES[mode] <= 4)

    @classmethod
    def _decode(cls, words: Sequence[int], version: int) -> DispatchCommand:
        mode, power_high, power_low, functions, soc_min, soc_max, *setpoints = words
        return cls(
            mode=cls._MODES.get(mode),
            power_w=modbus.unpack_s32(power_high, power_low) * cls._POWER_STEP_W,
            functions=DispatchFunctions._decode(functions, version),
            soc_min_pct=soc_min,
            soc_max_pct=soc_max,
            reserve_soc_pct=setpoints[0] if version >= 2 else None,
            pv_limit_pct=setpoints[1] / cls._PV_STEPS_PER_PERCENT if version >= 3 else None,
        )

    def _encode_edit(self, before: DispatchCommand, words: list[int], version: int) -> list[int]:
        if before.mode is not self.mode:
            if self.mode is None or not self._supports_mode(self.mode, version):
                raise ValueError("Unsupported Remote Dispatch mode")
            words[0] = self._MODE_CODES[self.mode]

        if before.power_w != self.power_w or type(self.power_w) is not int:
            step = self._POWER_STEP_W
            minimum, maximum = -(1 << 31) * step, ((1 << 31) - 1) * step
            if type(self.power_w) is not int or not minimum <= self.power_w <= maximum or self.power_w % step:
                raise ValueError(f"Power must be {minimum} to {maximum} W in {step} W steps")
            words[1], words[2] = modbus.pack_s32(self.power_w // step)

        words[3] = self.functions._encode_edit(before.functions, words[3], version)
        bounds_changed = (before.soc_min_pct, before.soc_max_pct) != (self.soc_min_pct, self.soc_max_pct)
        if bounds_changed or type(self.soc_min_pct) is not int or type(self.soc_max_pct) is not int:
            self._validate_soc_bounds()
            words[4], words[5] = self.soc_min_pct, self.soc_max_pct

        reserve = self.reserve_soc_pct
        reserve_changed = before.reserve_soc_pct != reserve or (reserve is not None and type(reserve) is not int)
        if reserve_changed or (
            self.functions.battery_reserve_enabled and (bounds_changed or not before.functions.battery_reserve_enabled)
        ):
            if version < 2:
                raise ValueError("Battery reserve requires Remote Dispatch V2 or V3")
            words[6] = self._validated_reserve_soc()

        pv_limit = self.pv_limit_pct
        if (
            before.pv_limit_pct != pv_limit
            or (pv_limit is not None and type(pv_limit) not in (int, float))
            or (self.functions.pv_limit_enabled and not before.functions.pv_limit_enabled)
        ):
            if version < 3:
                raise ValueError("PV limiting requires Remote Dispatch V3")
            words[7] = round(self._validated_pv_limit() * self._PV_STEPS_PER_PERCENT)
        return words

    def _validate_soc_bounds(self) -> None:
        low, high = self.soc_min_pct, self.soc_max_pct
        if type(low) is not int or type(high) is not int or not 0 <= low < high <= 100:
            raise ValueError("Dispatch SOC bounds must be whole percentages with 0 <= min < max <= 100")

    def _validated_reserve_soc(self) -> int:
        reserve = self.reserve_soc_pct
        if reserve is None:
            raise ValueError("Set battery reserve SOC before enabling it")
        # The lower hardware limit (over-discharge SOC) is outside the dispatch registers.
        if type(reserve) is not int or not 0 <= reserve <= self.soc_max_pct:
            raise ValueError("Battery reserve SOC must be a whole percentage up to the SOC ceiling")
        return reserve

    def _validated_pv_limit(self) -> float:
        percent = self.pv_limit_pct
        if percent is None:
            raise ValueError("Set PV limit before enabling it")
        if type(percent) not in (int, float) or not 0 <= percent <= 100 or percent != round(percent, 2):
            raise ValueError("PV limit must be 0 to 100% in 0.01% steps")
        return percent


@dataclass(frozen=True)
class DispatchPeriod:
    _HEADER_WORD_COUNT: ClassVar[int] = 3

    enabled: bool | None
    start: time | None
    end: time | None
    command: DispatchCommand

    @classmethod
    def _decode(cls, words: Sequence[int], version: int) -> DispatchPeriod:
        enabled, start, end, *command = words
        return cls(
            bool(enabled) if enabled in (0, 1) else None,
            cls._decode_time(start),
            cls._decode_time(end),
            DispatchCommand._decode(command, version),
        )

    def _encode_edit(self, before: DispatchPeriod, words: list[int], version: int) -> list[int]:
        if before.enabled is not self.enabled:
            if not isinstance(self.enabled, bool):
                raise ValueError("Dispatch period switch must be on or off")
            words[0] = int(self.enabled)

        if self.enabled:
            if self.start is None or self.end is None:
                raise ValueError("Set the dispatch period start and end before enabling it")
            if not self.command._supports_mode(self.command.mode, version):
                raise ValueError("Set a supported mode before activating the dispatch command")
            self.command._validate_soc_bounds()
            if self.command.functions.battery_reserve_enabled:
                self.command._validated_reserve_soc()
            if self.command.functions.pv_limit_enabled:
                self.command._validated_pv_limit()

        if self.enabled or before.start != self.start:
            words[1] = self._encode_time(self.start)
        if self.enabled or before.end != self.end:
            words[2] = self._encode_time(self.end)
        words[self._HEADER_WORD_COUNT :] = self.command._encode_edit(
            before.command, words[self._HEADER_WORD_COUNT :], version
        )
        return words

    @staticmethod
    def _decode_time(word: int) -> time | None:
        hour, minute = word >> 8, word & 0xFF
        return time(hour, minute) if hour < 24 and minute < 60 else None

    @staticmethod
    def _encode_time(value: time | None) -> int:
        if not isinstance(value, time) or value.tzinfo is not None or value.second or value.microsecond:
            raise ValueError("Dispatch time must be an inverter-local time in whole minutes")
        return (value.hour << 8) | value.minute


@dataclass(frozen=True, init=False)
class RemoteDispatch:
    """A holding-register snapshot with validated edits and a baseline for write planning."""

    SUPPORTED_VERSIONS: ClassVar[frozenset[int]] = frozenset(DispatchCommand._WORD_COUNTS)
    _SETTINGS_COUNT: ClassVar[int] = 5
    _REALTIME_OFFSET: ClassVar[int] = _SETTINGS_COUNT
    # Periods 2–6 share period 1's layout despite the stale reserved labels in §6.2.1.
    _PERIOD_OFFSET: ClassVar[int] = 16
    _PERIOD_STRIDE: ClassVar[int] = 14
    _PERIOD_COUNT: ClassVar[int] = 6
    _PERIOD_OFFSETS: ClassVar[range] = range(
        _PERIOD_OFFSET, _PERIOD_OFFSET + _PERIOD_STRIDE * _PERIOD_COUNT, _PERIOD_STRIDE
    )

    version: int
    settings: DispatchSettings
    realtime: DispatchCommand
    periods: tuple[DispatchPeriod, ...]
    _holding: tuple[int, ...] = field(repr=False)
    _original_holding: tuple[int, ...] = field(repr=False, compare=False)

    def __init__(self, version: int, words: Sequence[int]) -> None:
        if type(version) is not int or version not in self.SUPPORTED_VERSIONS:
            raise ValueError("Unsupported Remote Dispatch version")
        if len(words) != HOLDING_COUNT:
            raise ValueError(f"Expected {HOLDING_COUNT} Remote Dispatch holding registers")

        # SolisCloud may return signed words for unsigned fields.
        holding = tuple(map(modbus.to_u16, words))
        command_count = DispatchCommand._WORD_COUNTS[version]
        realtime = holding[self._REALTIME_OFFSET : self._REALTIME_OFFSET + command_count]
        period_word_count = DispatchPeriod._HEADER_WORD_COUNT + command_count
        periods = tuple(
            DispatchPeriod._decode(holding[offset : offset + period_word_count], version)
            for offset in self._PERIOD_OFFSETS
        )
        object.__setattr__(self, "version", version)
        object.__setattr__(self, "settings", DispatchSettings._decode(holding[: self._SETTINGS_COUNT]))
        object.__setattr__(self, "realtime", DispatchCommand._decode(realtime, version))
        object.__setattr__(self, "periods", periods)
        object.__setattr__(self, "_holding", holding)
        object.__setattr__(self, "_original_holding", holding)

    @classmethod
    def from_holding_registers(cls, version: int, words: Sequence[int]) -> RemoteDispatch:
        return cls(version, words)

    def to_diagnostic(self) -> dict[str, object]:
        return {
            "version": self.version,
            "settings": asdict(self.settings),
            "realtime": asdict(self.realtime),
            "periods": tuple(asdict(period) for period in self.periods),
        }

    def register_writes(self) -> tuple[modbus.RegisterWrite, ...]:
        """Return changed blocks relative to the last read or acknowledged write."""
        if self._holding == self._original_holding:
            return ()

        command_count = DispatchCommand._WORD_COUNTS[self.version]
        blocks = (
            (0, self._SETTINGS_COUNT),
            (self._REALTIME_OFFSET, command_count),
            *((offset, DispatchPeriod._HEADER_WORD_COUNT + command_count) for offset in self._PERIOD_OFFSETS),
        )
        writes = []
        for offset, count in blocks:
            words = self._holding[offset : offset + count]
            if words != self._original_holding[offset : offset + count]:
                writes.append(modbus.RegisterWrite(HOLDING_START + offset, words))
        return tuple(writes)

    def as_written(self) -> RemoteDispatch:
        if self._holding == self._original_holding:
            return self
        return RemoteDispatch(self.version, self._holding)

    def start(self) -> RemoteDispatch:
        self.settings._validate_failsafe()
        return self._with_holding_block(DispatchSettings._MASTER_WORD, (1,))

    def stop(self) -> RemoteDispatch:
        return self._with_holding_block(DispatchSettings._MASTER_WORD, (0,))

    def with_settings(self, settings: DispatchSettings) -> RemoteDispatch:
        words = list(self._holding[: self._SETTINGS_COUNT])
        return self._with_holding_block(0, settings._encode_edit(self.settings, words))

    def with_failsafe_minutes(self, minutes: int) -> RemoteDispatch:
        settings = replace(self.settings, failsafe_minutes=minutes)
        settings._validate_failsafe()
        return self._with_holding_block(DispatchSettings._FAILSAFE_WORD, (minutes,))

    def with_import_limit_enabled(self, enabled: bool) -> RemoteDispatch:
        return self.with_settings(
            replace(self.settings, import_limit=replace(self.settings.import_limit, enabled=enabled))
        )

    def with_import_limit_watts(self, watts: int | None) -> RemoteDispatch:
        return self.with_settings(replace(self.settings, import_limit=replace(self.settings.import_limit, watts=watts)))

    def with_export_limit_enabled(self, enabled: bool) -> RemoteDispatch:
        return self.with_settings(
            replace(self.settings, export_limit=replace(self.settings.export_limit, enabled=enabled))
        )

    def with_export_limit_watts(self, watts: int | None) -> RemoteDispatch:
        return self.with_settings(replace(self.settings, export_limit=replace(self.settings.export_limit, watts=watts)))

    def with_realtime(self, command: DispatchCommand) -> RemoteDispatch:
        offset = self._REALTIME_OFFSET
        words = list(self._holding[offset : offset + DispatchCommand._WORD_COUNTS[self.version]])
        return self._with_holding_block(offset, command._encode_edit(self.realtime, words, self.version))

    def period(self, number: int) -> DispatchPeriod:
        if type(number) is not int or not 1 <= number <= self._PERIOD_COUNT:
            raise ValueError(f"Dispatch period {number} is not available")
        return self.periods[number - 1]

    def with_period(self, number: int, period: DispatchPeriod) -> RemoteDispatch:
        before = self.period(number)
        offset = self._PERIOD_OFFSETS[number - 1]
        count = DispatchPeriod._HEADER_WORD_COUNT + DispatchCommand._WORD_COUNTS[self.version]
        words = list(self._holding[offset : offset + count])
        return self._with_holding_block(offset, period._encode_edit(before, words, self.version))

    def _with_holding_block(self, offset: int, words: Sequence[int]) -> RemoteDispatch:
        holding = (*self._holding[:offset], *words, *self._holding[offset + len(words) :])
        if holding == self._holding:
            return self
        updated = RemoteDispatch(self.version, holding)
        object.__setattr__(updated, "_original_holding", self._original_holding)
        return updated
