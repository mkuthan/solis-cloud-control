from typing import TYPE_CHECKING

import pytest

from custom_components.solis_cloud_control.api.solis_api_error import SolisCloudControlApiError
from custom_components.solis_cloud_control.domain.remote_dispatch import DispatchVersion
from custom_components.solis_cloud_control.inverters.inverter import (
    Inverter,
    InverterAllowExport,
    InverterBatteryForceChargeSOC,
    InverterBatteryMaxChargeCurrent,
    InverterBatteryMaxChargeSOC,
    InverterBatteryMaxDischargeCurrent,
    InverterBatteryOverDischargeSOC,
    InverterBatteryRecoverySOC,
    InverterBatteryReserveSOC,
    InverterChargeDischargeSettings,
    InverterChargeDischargeSlots,
    InverterExportCalibration,
    InverterGridPeakShaving,
    InverterGridPeakShavingPower,
    InverterInfo,
    InverterMaxExportPower,
    InverterMaxOutputPower,
    InverterMpptScanInterval,
    InverterMpptScanning,
    InverterOnOff,
    InverterPeakShavingBaselineSOC,
    InverterPeakShavingMaxUsableGridPower,
    InverterPowerLimit,
    InverterRemoteDispatch,
    InverterRemoteDispatchCommand,
    InverterRemoteDispatchFailsafe,
    InverterRemoteDispatchPeriods,
    InverterRemoteDispatchPowerLimit,
    InverterRemoteDispatchPvLimit,
    InverterRemoteDispatchReserveSOC,
    InverterStorageMode,
    InverterTime,
)
from custom_components.solis_cloud_control.inverters.inverter_factory import (
    create_inverter,
)
from tests.helpers import ensure

if TYPE_CHECKING:
    from tests.fakes import FakeSolisApiClient

INVERTER_SN = "any serial number"


async def test_create_inverter_info(api_client: FakeSolisApiClient) -> None:
    api_client.inverter_details_response = {
        "model": "any model",
        "version": "any version",
        "machine": "any machine",
        "energyStorageControl": "any storage control",
        "smartSupport": "any smart support",
        "generatorSupport": "any generator support",
        "collectorModel": "any collector model",
        "power": "any power",
        "powerStr": "any power str",
        "parallelNumber": "any parallel number",
        "parallelBattery": "any parallel battery",
    }

    result = (await create_inverter(api_client, INVERTER_SN)).info

    assert result.serial_number == INVERTER_SN
    assert result.model == "any model"
    assert result.version == "any version"
    assert result.machine == "any machine"
    assert result.energy_storage_control == "any storage control"
    assert result.smart_support == "any smart support"
    assert result.generator_support == "any generator support"
    assert result.collector_model == "any collector model"
    assert result.power == "any power"
    assert result.power_unit == "any power str"
    assert result.parallel_number == "any parallel number"
    assert result.parallel_battery == "any parallel battery"
    assert result.tou_v2_mode is None
    assert result.remote_dispatch == (0, 0)


async def test_create_inverter_info_missing_fields(api_client: FakeSolisApiClient) -> None:
    result = (await create_inverter(api_client, INVERTER_SN)).info

    assert result.serial_number == INVERTER_SN
    assert result.model is None
    assert result.version is None
    assert result.machine is None
    assert result.energy_storage_control is None
    assert result.smart_support is None
    assert result.generator_support is None
    assert result.collector_model is None
    assert result.power is None
    assert result.power_unit is None
    assert result.tou_v2_mode is None
    assert result.remote_dispatch == (0, 0)


async def test_create_inverter_details_error(api_client: FakeSolisApiClient) -> None:
    api_client.inverter_details_error = SolisCloudControlApiError("any error")

    with pytest.raises(SolisCloudControlApiError):
        await create_inverter(api_client, INVERTER_SN)


async def test_create_string_inverter(api_client: FakeSolisApiClient) -> None:
    api_client.inverter_details_response = {"energyStorageControl": "0"}

    api_client.read_registers_error = SolisCloudControlApiError("string inverters must not read dispatch registers")

    result = await create_inverter(api_client, INVERTER_SN)

    expected = Inverter(
        info=result.info,
        on_off=InverterOnOff(on_cid=48, off_cid=53),
        time=InverterTime(cid=18),
        power_limit=InverterPowerLimit(),
    )

    assert result == expected


async def test_create_hybrid_inverter(api_client: FakeSolisApiClient) -> None:
    api_client.inverter_details_response = {"energyStorageControl": "1"}

    result = await create_inverter(api_client, INVERTER_SN)

    expected = Inverter(
        info=result.info,
        on_off=InverterOnOff(),
        time=InverterTime(),
        storage_mode=InverterStorageMode(),
        charge_discharge_slots=None,
        charge_discharge_settings=InverterChargeDischargeSettings(),
        max_output_power=InverterMaxOutputPower(),
        max_export_power=InverterMaxExportPower(),
        export_calibration=InverterExportCalibration(),
        allow_export=InverterAllowExport(),
        battery_reserve_soc=InverterBatteryReserveSOC(),
        battery_over_discharge_soc=InverterBatteryOverDischargeSOC(),
        battery_force_charge_soc=InverterBatteryForceChargeSOC(),
        battery_recovery_soc=InverterBatteryRecoverySOC(),
        battery_max_charge_soc=InverterBatteryMaxChargeSOC(),
        battery_max_charge_current=InverterBatteryMaxChargeCurrent(),
        battery_max_discharge_current=InverterBatteryMaxDischargeCurrent(),
        mppt_scan_interval=InverterMpptScanInterval(),
        mppt_scanning=InverterMpptScanning(),
        peak_shaving_max_usable_grid_power=InverterPeakShavingMaxUsableGridPower(),
        peak_shaving_baseline_soc=InverterPeakShavingBaselineSOC(),
        grid_peak_shaving=InverterGridPeakShaving(),
        grid_peak_shaving_power=InverterGridPeakShavingPower(),
        remote_dispatch=None,
    )

    assert result == expected


async def test_create_hybrid_inverter_tou_v2_enabled(api_client: FakeSolisApiClient) -> None:
    api_client.inverter_details_response = {"energyStorageControl": "1"}
    api_client.cids[6798] = InverterInfo.TOU_V2_MODE

    result = await create_inverter(api_client, INVERTER_SN)

    assert result.charge_discharge_slots == InverterChargeDischargeSlots()
    assert result.charge_discharge_settings is None


async def test_create_inverter_tou_v2_read_error(api_client: FakeSolisApiClient) -> None:
    api_client.inverter_details_response = {"energyStorageControl": "1"}
    api_client.read_error = SolisCloudControlApiError("any error")

    with pytest.raises(SolisCloudControlApiError):
        await create_inverter(api_client, INVERTER_SN)


@pytest.mark.parametrize(
    ("raw_version", "version", "reserve_soc", "pv_limit"),
    [
        (1, 1, None, None),
        (2, 2, InverterRemoteDispatchReserveSOC(), None),
        (3, 3, InverterRemoteDispatchReserveSOC(), InverterRemoteDispatchPvLimit()),
        (4, 3, InverterRemoteDispatchReserveSOC(), InverterRemoteDispatchPvLimit()),
    ],
)
async def test_create_hybrid_inverter_dispatch_enabled(
    api_client: FakeSolisApiClient,
    raw_version: int,
    version: int,
    reserve_soc: InverterRemoteDispatchReserveSOC | None,
    pv_limit: InverterRemoteDispatchPvLimit | None,
) -> None:
    signature = InverterInfo.REMOTE_DISPATCH_SIGNATURE
    api_client.inverter_details_response = {"energyStorageControl": "1"}
    api_client.registers = {34502: signature, 34503: raw_version}

    result = await create_inverter(api_client, INVERTER_SN)

    assert result.info.remote_dispatch == (signature, raw_version)
    assert result.remote_dispatch == InverterRemoteDispatch(
        version=ensure(DispatchVersion.from_register(version)),
        failsafe=InverterRemoteDispatchFailsafe(),
        import_limit=InverterRemoteDispatchPowerLimit(),
        export_limit=InverterRemoteDispatchPowerLimit(),
        realtime=InverterRemoteDispatchCommand(),
        periods=InverterRemoteDispatchPeriods(),
        reserve_soc=reserve_soc,
        pv_limit=pv_limit,
    )


@pytest.mark.parametrize(
    ("signature", "version"),
    [
        (0, 0),
        (0, 3),
        (InverterInfo.REMOTE_DISPATCH_SIGNATURE, 0),
        (InverterInfo.REMOTE_DISPATCH_SIGNATURE, -1),
        (1234, 3),
    ],
)
async def test_create_hybrid_inverter_dispatch_unavailable(
    api_client: FakeSolisApiClient, signature: int, version: int
) -> None:
    api_client.inverter_details_response = {"energyStorageControl": "1"}
    api_client.registers = {34502: signature, 34503: version}

    result = await create_inverter(api_client, INVERTER_SN)

    assert result.info.remote_dispatch == (signature, version)
    assert result.remote_dispatch is None


@pytest.mark.parametrize("version", [1, 2, 3])
async def test_create_hybrid_inverter_dispatch_max_power(api_client: FakeSolisApiClient, version: int) -> None:
    api_client.inverter_details_response = {
        "energyStorageControl": "1",
        "power": "10",
        "powerStr": "kW",
        "parallelNumber": "1",
    }
    api_client.registers = {34502: InverterInfo.REMOTE_DISPATCH_SIGNATURE, 34503: version}

    result = await create_inverter(api_client, INVERTER_SN)

    assert result.remote_dispatch is not None
    assert result.remote_dispatch.realtime == InverterRemoteDispatchCommand(max_power=10_000)
    assert result.remote_dispatch.periods == InverterRemoteDispatchPeriods(max_power=10_000)


async def test_create_inverter_dispatch_registers_read_error(api_client: FakeSolisApiClient) -> None:
    api_client.inverter_details_response = {"energyStorageControl": "1"}
    api_client.read_registers_error = SolisCloudControlApiError("any error")

    with pytest.raises(SolisCloudControlApiError):
        await create_inverter(api_client, INVERTER_SN)


async def test_create_hybrid_inverter_max_export_power(api_client: FakeSolisApiClient) -> None:
    api_client.inverter_details_response = {
        "energyStorageControl": "1",
        "power": "10",
        "powerStr": "kW",
        "parallelNumber": "2.0",
    }

    result = await create_inverter(api_client, INVERTER_SN)

    assert ensure(result.max_export_power).max_value == 2 * 10_000


@pytest.mark.parametrize("model", ["3105", "3126", "3173", "3315", "3316", "3331", "3332", "4104", "5305"])
async def test_create_hybrid_inverter_max_export_power_scale(api_client: FakeSolisApiClient, model: str) -> None:
    api_client.inverter_details_response = {"energyStorageControl": "1", "model": model}

    result = await create_inverter(api_client, INVERTER_SN)

    assert ensure(result.max_export_power).scale == 0.01


async def test_create_hybrid_inverter_battery_max_current(api_client: FakeSolisApiClient) -> None:
    api_client.inverter_details_response = {"energyStorageControl": "1", "parallelBattery": "2.0"}

    result = await create_inverter(api_client, INVERTER_SN)

    assert ensure(result.battery_max_charge_current).parallel_battery_count == 3
    assert ensure(result.battery_max_discharge_current).parallel_battery_count == 3
