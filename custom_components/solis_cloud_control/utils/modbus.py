"""Pure Modbus word and RTU frame helpers."""

from dataclasses import dataclass


def to_u16(word: int) -> int:
    return word & 0xFFFF


def unpack_s32(high: int, low: int) -> int:
    raw = high << 16 | low
    return raw - (1 << 32) if raw & (1 << 31) else raw


def pack_s32(value: int) -> tuple[int, int]:
    raw = value.to_bytes(4, "big", signed=True)
    return int.from_bytes(raw[:2], "big"), int.from_bytes(raw[2:], "big")


@dataclass(frozen=True)
class RegisterWrite:
    """One contiguous block of holding registers to write."""

    address: int
    words: tuple[int, ...]

    def to_rtu_frame(self, slave: int = 1) -> str:
        if not 1 <= len(self.words) <= 123:
            raise ValueError("FC16 requires between 1 and 123 register words")
        frame = bytearray((slave, 0x10))
        frame.extend(self.address.to_bytes(2, "big"))
        frame.extend(len(self.words).to_bytes(2, "big"))
        frame.append(2 * len(self.words))
        for word in self.words:
            frame.extend(word.to_bytes(2, "big"))
        frame.extend(RegisterWrite._crc16_modbus(frame).to_bytes(2, "little"))
        return frame.hex(" ").upper()

    @classmethod
    def from_rtu_frame(cls, frame: str) -> RegisterWrite:
        """Extract the register write from an FC16 RTU request."""
        raw = bytes.fromhex(frame)
        address = int.from_bytes(raw[2:4], "big")
        count = int.from_bytes(raw[4:6], "big")
        words = tuple(int.from_bytes(raw[offset : offset + 2], "big") for offset in range(7, 7 + 2 * count, 2))
        return cls(address, words)

    @staticmethod
    def _crc16_modbus(payload: bytes | bytearray) -> int:
        crc = 0xFFFF
        for byte in payload:
            crc ^= byte
            for _ in range(8):
                crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
        return crc
