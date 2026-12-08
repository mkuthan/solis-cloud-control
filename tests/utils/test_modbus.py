import pytest

from custom_components.solis_cloud_control.utils.modbus import (
    RegisterWrite,
    pack_s32,
    to_u16,
    unpack_s32,
)


@pytest.mark.parametrize(("value", "words"), [(0, (0, 0)), (-300, (0xFFFF, 0xFED4)), (0x12345678, (0x1234, 0x5678))])
def test_signed_word_pair(value: int, words: tuple[int, int]) -> None:
    assert pack_s32(value) == words
    assert unpack_s32(*words) == value


@pytest.mark.parametrize(("word", "expected"), [(0, 0), (0xAA55, 0xAA55), (-21931, 0xAA55), (-1, 0xFFFF)])
def test_to_u16(word: int, expected: int) -> None:
    assert to_u16(word) == expected


def test_register_write_rtu_round_trip() -> None:
    write = RegisterWrite(44100, (1, 5, 0x8001, 0xFFFF, 0))

    assert RegisterWrite.from_rtu_frame(write.to_rtu_frame(slave=2)) == write
