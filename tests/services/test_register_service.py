from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from custom_components.solis_cloud_control.api.solis_api_error import SolisCloudControlApiError
from custom_components.solis_cloud_control.domain.remote_dispatch import RegisterWrite
from custom_components.solis_cloud_control.services.register_service import RegisterService, RegisterServiceError
from custom_components.solis_cloud_control.utils.modbus import build_write_registers_frame

if TYPE_CHECKING:
    from custom_components.solis_cloud_control.inverters.inverter import Inverter
    from tests.fakes import FakeSolisApiClient


@pytest.fixture
def register_service(api_client: FakeSolisApiClient, any_inverter: Inverter) -> RegisterService:
    return RegisterService(api_client, any_inverter)


async def test_read_all_reads_holding(register_service: RegisterService, api_client: FakeSolisApiClient) -> None:
    api_client.registers = {addr: addr for addr in range(44100, 44200)}

    registers = await register_service.read_all()

    assert api_client.read_registers_calls == [(44100, "03", 100, 60)]
    assert sorted(registers) == [*range(44100, 44200)]
    assert registers[44100] == 44100
    assert registers[44199] == 44199


async def test_read_all_normalizes_signed_words(
    register_service: RegisterService, api_client: FakeSolisApiClient
) -> None:
    api_client.registers = {44100: -1, 44199: -1}

    registers = await register_service.read_all()

    assert registers[44100] == 0xFFFF
    assert registers[44199] == 0xFFFF


async def test_read_all_does_not_probe_capability(
    register_service: RegisterService, api_client: FakeSolisApiClient
) -> None:
    # Feature detection happens once in the inverter factory, a layout means the feature is supported
    registers = await register_service.read_all()

    assert len(api_client.read_registers_calls) == 1
    assert len(registers) == 100


async def test_read_all_without_remote_dispatch(api_client: FakeSolisApiClient, any_inverter: Inverter) -> None:
    service = RegisterService(api_client, replace(any_inverter, remote_dispatch_master=None))

    assert await service.read_all() == {}
    assert api_client.read_registers_calls == []


async def test_read_all_api_error(register_service: RegisterService, api_client: FakeSolisApiClient) -> None:
    api_client.read_registers_error = SolisCloudControlApiError("any error")

    with pytest.raises(RegisterServiceError, match="any error"):
        await register_service.read_all()


async def test_write_sends_full_block(register_service: RegisterService, api_client: FakeSolisApiClient) -> None:
    write = RegisterWrite(44100, (1, 5, 0x8001, 0xFFFF, 0))

    await register_service.write([write])

    assert api_client.at_command_frames == [build_write_registers_frame(44100, write.words)]
    assert api_client.read_registers_calls == []


async def test_write_sends_multiple_blocks_in_order(
    register_service: RegisterService, api_client: FakeSolisApiClient
) -> None:
    writes = [
        RegisterWrite(44100, (1, 5, 0, 0, 0)),
        RegisterWrite(44105, (2, 0, 0, 0, 10, 90)),
    ]

    await register_service.write(writes)

    assert api_client.at_command_frames == [
        build_write_registers_frame(44100, writes[0].words),
        build_write_registers_frame(44105, writes[1].words),
    ]


async def test_write_does_nothing_without_blocks(
    register_service: RegisterService, api_client: FakeSolisApiClient
) -> None:
    await register_service.write([])

    assert api_client.at_command_frames == []


async def test_write_api_error(register_service: RegisterService, api_client: FakeSolisApiClient) -> None:
    api_client.control_at_command_error = SolisCloudControlApiError("any error")

    with pytest.raises(RegisterServiceError, match="any error"):
        await register_service.write([RegisterWrite(44100, (0,))])
