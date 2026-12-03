from dataclasses import replace
from datetime import time

import pytest

from custom_components.solis_cloud_control.domain.remote_dispatch import (
    HOLDING_COUNT,
    HOLDING_START,
    DispatchCommand,
    DispatchFunctions,
    DispatchMode,
    DispatchPowerLimit,
    DispatchVersion,
    RemoteDispatch,
)
from custom_components.solis_cloud_control.utils.modbus import RegisterWrite
from tests.helpers import ensure


@pytest.fixture
def holding() -> list[int]:
    settings = [0, 5, 0x8001, -1, 0]
    realtime = [2, -1, -300, 0b10_01_10_01_10_01_10_01, 10, 90, 40, 7564]
    periods = [
        [0, hour << 8 | 15, hour << 8 | 55, 4, 0, 0, 0, 0, 100, 42, 8765, 0xAAAA, 0xBBBB, 0xCCCC]
        for hour in range(1, 7)
    ]
    return [*settings, *realtime, 0xAAAA, 0xBBBB, 0xCCCC, *(word for period in periods for word in period)]


@pytest.fixture
def dispatch(holding: list[int]) -> RemoteDispatch:
    return RemoteDispatch.from_holding_registers(DispatchVersion.v3(), holding)


def test_rejects_incomplete_holding_block() -> None:
    with pytest.raises(ValueError, match="holding registers"):
        RemoteDispatch.from_holding_registers(DispatchVersion.v3(), [0] * (HOLDING_COUNT - 1))


@pytest.mark.parametrize(("raw", "expected"), [(1, 1), (2, 2), (3, 3), (4, 3), (0xFFFF, 3)])
def test_version_from_register(raw: int, expected: int) -> None:
    assert ensure(DispatchVersion.from_register(raw)).number == expected


@pytest.mark.parametrize("raw", [0, -1])
def test_version_from_register_rejects_missing_version(raw: int) -> None:
    assert DispatchVersion.from_register(raw) is None


def test_version_capabilities_grow_with_version() -> None:
    v1, v2, v3 = DispatchVersion.v1(), DispatchVersion.v2(), DispatchVersion.v3()

    assert not v1.has_reserve_soc and not v1.has_pv_limit
    assert v2.has_reserve_soc and not v2.has_pv_limit
    assert v3.has_reserve_soc and v3.has_pv_limit
    assert v1.modes < v2.modes == v3.modes
    assert v1.functions < v2.functions < v3.functions


@pytest.mark.parametrize("version", [1, 2, 3])
def test_decode_snapshot(holding: list[int], version: int) -> None:
    dispatch = RemoteDispatch.from_holding_registers(ensure(DispatchVersion.from_register(version)), holding)

    assert dispatch.version == ensure(DispatchVersion.from_register(version))
    assert dispatch.settings.enabled is False
    assert dispatch.settings.failsafe_minutes == 5
    assert dispatch.settings.import_limit == DispatchPowerLimit(enabled=True, watts=None)
    assert dispatch.settings.export_limit == DispatchPowerLimit(enabled=False, watts=0)
    assert dispatch.realtime == DispatchCommand(
        mode=DispatchMode.BATTERY_POWER,
        power_w=-3000,
        functions=DispatchFunctions(
            pv_shutdown=False,
            digital_output_closed=True,
            allow_grid_charge=True,
            off_grid_battery_standby=True,
            battery_reserve_enabled=False if version >= 2 else None,
            disable_discharge=True if version >= 2 else None,
            demand_control_enabled=False if version >= 2 else None,
            pv_limit_enabled=True if version >= 3 else None,
        ),
        soc_min_pct=10,
        soc_max_pct=90,
        reserve_soc_pct=40 if version >= 2 else None,
        pv_limit_pct=75.64 if version >= 3 else None,
    )
    assert len(dispatch.periods) == 6
    for number, period in enumerate(dispatch.periods, start=1):
        assert dispatch.period(number) == period
        assert period.enabled is False
        assert period.start == time(number, 15)
        assert period.end == time(number, 55)
        assert period.command.mode == DispatchMode.GRID_PORT_POWER
        assert period.command.reserve_soc_pct == (42 if version >= 2 else None)
        assert period.command.pv_limit_pct == (87.65 if version >= 3 else None)


def test_unrecognized_period_data_does_not_hide_other_periods(holding: list[int]) -> None:
    holding[16:25] = [2, 0x1800, 0x003C, 99, 0, 0, 3, 0, 100]
    dispatch = RemoteDispatch.from_holding_registers(DispatchVersion.v3(), holding)

    first = dispatch.period(1)
    assert first.enabled is None
    assert first.start is None
    assert first.end is None
    assert first.command.mode is None
    assert first.command.functions.pv_shutdown is None
    assert dispatch.period(2).start == time(2, 15)


@pytest.mark.parametrize(("version", "command_count"), [(1, 6), (2, 7), (3, 8)])
def test_edits_write_only_changed_blocks_and_preserve_directives(
    holding: list[int], version: int, command_count: int
) -> None:
    holding[92] = 0xFFFF  # Invalid directives and unsupported pairs must survive unrelated edits.
    before = RemoteDispatch.from_holding_registers(ensure(DispatchVersion.from_register(version)), holding)
    updated = before.with_realtime(replace(before.realtime, power_w=1230))
    updated = updated.with_period(6, replace(updated.period(6), start=time(7, 30)))

    realtime = holding[5 : 5 + command_count]
    realtime[1:3] = [0, 123]
    period = holding[86 : 86 + 3 + command_count]
    period[1] = 0x071E
    assert updated.register_writes() == (RegisterWrite(44105, tuple(realtime)), RegisterWrite(44186, tuple(period)))
    assert before.period(6).start == time(6, 15)
    assert before.periods[:5] == updated.periods[:5]


def test_edit_directives_preserves_grid_charge_polarity(dispatch: RemoteDispatch) -> None:
    functions = DispatchFunctions(True, False, False, False, True, False, True, False)
    updated = dispatch.with_realtime(replace(dispatch.realtime, functions=functions))

    assert updated.register_writes() == (
        RegisterWrite(44105, (2, 0xFFFF, 0xFED4, 0b01_10_01_10_01_10_01_10, 10, 90, 40, 7564)),
    )


def test_edit_limits_preserves_unknown_switch_bits(dispatch: RemoteDispatch) -> None:
    updated = dispatch.with_import_limit_enabled(False).with_import_limit_watts(3500).with_export_limit_enabled(True)
    updated = updated.with_export_limit_watts(None)

    assert updated.register_writes() == (RegisterWrite(HOLDING_START, (0, 5, 0x8002, 35, 0xFFFF)),)


@pytest.mark.parametrize("watts", [-100, 150, 6_553_500, True])
def test_rejects_invalid_limit_watts(dispatch: RemoteDispatch, watts: int) -> None:
    with pytest.raises(ValueError, match="Power limit"):
        dispatch.with_import_limit_watts(watts)


@pytest.mark.parametrize("enabled", [0, 1, None])
def test_rejects_invalid_limit_switch(dispatch: RemoteDispatch, enabled: bool) -> None:
    with pytest.raises(ValueError, match="on or off"):
        dispatch.with_export_limit_enabled(enabled)


def test_start_writes_full_settings_block(dispatch: RemoteDispatch) -> None:
    updated = dispatch.with_failsafe_minutes(15).start()

    assert updated.register_writes() == (RegisterWrite(HOLDING_START, (1, 15, 0x8001, 0xFFFF, 0)),)
    assert dispatch.settings.failsafe_minutes == 5


def test_stopping_acknowledged_dispatch_writes_full_settings_block(dispatch: RemoteDispatch) -> None:
    written = dispatch.start().as_written()

    assert written.register_writes() == ()
    assert written.stop().register_writes() == (RegisterWrite(HOLDING_START, (0, 5, 0x8001, 0xFFFF, 0)),)


def test_reverting_edit_drops_pending_write(dispatch: RemoteDispatch) -> None:
    assert dispatch.start().stop().register_writes() == ()


def test_start_requires_configured_failsafe() -> None:
    dispatch = RemoteDispatch.from_holding_registers(DispatchVersion.v3(), [0] * HOLDING_COUNT)

    with pytest.raises(ValueError, match="failsafe"):
        dispatch.start()


@pytest.mark.parametrize("minutes", [0, -1, 1441, True])
def test_rejects_invalid_failsafe(dispatch: RemoteDispatch, minutes: int) -> None:
    with pytest.raises(ValueError, match="failsafe"):
        dispatch.with_failsafe_minutes(minutes)


def test_settings_edit_cannot_bypass_start_or_failsafe_validation(dispatch: RemoteDispatch) -> None:
    with pytest.raises(ValueError, match="start or stop"):
        dispatch.with_settings(replace(dispatch.settings, enabled=True))

    started = dispatch.start()
    with pytest.raises(ValueError, match="failsafe"):
        started.with_settings(replace(started.settings, failsafe_minutes=0))


@pytest.mark.parametrize(
    ("version", "edit", "message"),
    [
        (1, {"mode": DispatchMode.SELF_CONSUMPTION}, "Unsupported Remote Dispatch mode"),
        (3, {"power_w": 111}, "10 W steps"),
        (3, {"soc_max_pct": 10}, "SOC bounds"),
        (1, {"reserve_soc_pct": 45}, "Battery reserve requires"),
        (2, {"pv_limit_pct": 75.01}, "PV limiting requires"),
        (
            1,
            {
                "functions": DispatchFunctions(
                    demand_control_enabled=True,
                    pv_shutdown=False,
                    digital_output_closed=True,
                    allow_grid_charge=True,
                    off_grid_battery_standby=True,
                )
            },
            "not supported",
        ),
    ],
)
def test_rejects_invalid_command_edit(holding: list[int], version: int, edit: dict, message: str) -> None:
    dispatch = RemoteDispatch.from_holding_registers(ensure(DispatchVersion.from_register(version)), holding)

    with pytest.raises(ValueError, match=message):
        dispatch.with_realtime(replace(dispatch.realtime, **edit))


def test_soc_ceiling_cannot_be_lowered_below_enabled_battery_reserve(dispatch: RemoteDispatch) -> None:
    functions = replace(dispatch.realtime.functions, battery_reserve_enabled=True)
    dispatch = dispatch.with_realtime(replace(dispatch.realtime, functions=functions))

    with pytest.raises(ValueError, match="SOC ceiling"):
        dispatch.with_realtime(replace(dispatch.realtime, soc_max_pct=39))


def test_cannot_enable_pv_limit_with_out_of_range_setpoint(holding: list[int]) -> None:
    holding[8] = 0
    holding[12] = 10001
    dispatch = RemoteDispatch.from_holding_registers(DispatchVersion.v3(), holding)
    functions = replace(dispatch.realtime.functions, pv_limit_enabled=True)

    with pytest.raises(ValueError, match="PV limit"):
        dispatch.with_realtime(replace(dispatch.realtime, functions=functions))


@pytest.mark.parametrize("number", [0, -1, 7])
def test_rejects_invalid_period_number(dispatch: RemoteDispatch, number: int) -> None:
    with pytest.raises(ValueError, match="not available"):
        dispatch.with_period(number, dispatch.period(1))


def test_rejects_period_time_with_seconds(dispatch: RemoteDispatch) -> None:
    with pytest.raises(ValueError, match="whole minutes"):
        dispatch.with_period(1, replace(dispatch.period(1), start=time(8, 30, 1)))


def test_enabling_period_preserves_times_and_command(dispatch: RemoteDispatch, holding: list[int]) -> None:
    updated = dispatch.with_period(1, replace(dispatch.period(1), enabled=True))

    assert updated.register_writes() == (RegisterWrite(44116, (1, *holding[17:27])),)


def test_enabling_period_requires_start_and_end(holding: list[int]) -> None:
    holding[17] = 0xFFFF
    dispatch = RemoteDispatch.from_holding_registers(DispatchVersion.v3(), holding)

    with pytest.raises(ValueError, match="start and end"):
        dispatch.with_period(1, replace(dispatch.period(1), enabled=True))


def test_period_edit_cannot_clear_time_while_enabled(dispatch: RemoteDispatch) -> None:
    dispatch = dispatch.with_period(1, replace(dispatch.period(1), enabled=True))

    with pytest.raises(ValueError, match="start and end"):
        dispatch.with_period(1, replace(dispatch.period(1), end=None))


def test_can_disable_period_with_unrecognized_start_time(holding: list[int]) -> None:
    holding[16:18] = [1, 0xFFFF]
    dispatch = RemoteDispatch.from_holding_registers(DispatchVersion.v3(), holding)

    updated = dispatch.with_period(1, replace(dispatch.period(1), enabled=False))

    assert updated.register_writes() == (RegisterWrite(44116, (0, *holding[17:27])),)


def test_period_command_edit_preserves_disabled_directives(dispatch: RemoteDispatch) -> None:
    period = dispatch.period(6)
    command = replace(
        period.command,
        mode=DispatchMode.BATTERY_POWER,
        power_w=1230,
        soc_min_pct=20,
        soc_max_pct=80,
        reserve_soc_pct=37,
        pv_limit_pct=12.34,
    )
    updated = dispatch.with_period(6, replace(period, command=command))

    assert updated.register_writes() == (RegisterWrite(44186, (0, 0x060F, 0x0637, 2, 0, 123, 0, 20, 80, 37, 1234)),)


def test_str_lists_raw_registers(holding: list[int]) -> None:
    dispatch = RemoteDispatch.from_holding_registers(DispatchVersion.v3(), holding)
    expected = ", ".join(f"{HOLDING_START + i}: '{w & 0xFFFF}'" for i, w in enumerate(holding))
    assert str(dispatch) == expected
