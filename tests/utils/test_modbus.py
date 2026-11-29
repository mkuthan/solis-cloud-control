import pytest

from custom_components.solis_cloud_control.utils.modbus import (
    build_write_registers_frame,
    pack_s32,
    parse_write_registers_frame,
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


def test_write_registers_frame_round_trip() -> None:
    address = 44100
    words = [1, 5, 0x8001, 0xFFFF, 0]

    assert parse_write_registers_frame(build_write_registers_frame(address, words)) == (address, words)
