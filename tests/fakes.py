from dataclasses import dataclass, field
from typing import Any, cast

from custom_components.solis_cloud_control.api.solis_api_protocol import DEFAULT_MAX_RETRY_TIME_SECONDS


@dataclass
class FakeSolisApiClient:
    """In-memory Solis API: values are read from and written to ``cids``."""

    cids: dict[int, str] = field(default_factory=dict)
    cids_old: dict[int, str | None] = field(default_factory=dict)
    inverter_details_response: dict[str, Any] = field(default_factory=dict)
    registers: dict[int, int] = field(default_factory=dict)
    read_registers_calls: list[tuple[int, str, int, float]] = field(default_factory=list)
    at_command_frames: list[str] = field(default_factory=list)
    read_max_retry_time: float | None = None
    read_batch_max_retry_time: float | None = None

    read_error: Exception | None = None
    read_batch_error: Exception | None = None
    read_registers_error: Exception | None = None
    control_at_command_error: Exception | None = None
    control_error: Exception | None = None
    inverter_details_error: Exception | None = None

    async def read(
        self,
        inverter_sn: str,  # noqa: ARG002
        cid: int,
        max_retry_time: float = DEFAULT_MAX_RETRY_TIME_SECONDS,
    ) -> str:
        self.read_max_retry_time = max_retry_time

        if self.read_error is not None:
            raise self.read_error

        # Unknown cids are reported as None on purpose, so that entities exercise the "no data" path
        return cast("str", self.cids.get(cid))

    async def read_batch(
        self,
        inverter_sn: str,  # noqa: ARG002
        cids: list[int],
        max_retry_time: float = DEFAULT_MAX_RETRY_TIME_SECONDS,
    ) -> dict[int, str]:
        self.read_batch_max_retry_time = max_retry_time

        if self.read_batch_error is not None:
            raise self.read_batch_error

        return {cid: self.cids[cid] for cid in cids if cid in self.cids}

    async def read_registers(
        self,
        inverter_sn: str,  # noqa: ARG002
        addr: int,
        function_code: str = "03",
        register_number: int = 1,
        max_retry_time: float = DEFAULT_MAX_RETRY_TIME_SECONDS,
    ) -> list[int]:
        self.read_registers_calls.append((addr, function_code, register_number, max_retry_time))

        if self.read_registers_error is not None:
            raise self.read_registers_error

        # Unknown registers read as zero, like an inverter without the remote dispatch support
        return [self.registers.get(addr + offset, 0) for offset in range(register_number)]

    async def control(
        self,
        inverter_sn: str,  # noqa: ARG002
        cid: int,
        value: str,
        old_value: str | None = None,
        max_retry_time: float = DEFAULT_MAX_RETRY_TIME_SECONDS,  # noqa: ARG002
    ) -> None:
        if self.control_error is not None:
            raise self.control_error

        self.cids[cid] = value
        self.cids_old[cid] = old_value

    async def control_at_command(
        self,
        inverter_sn: str,  # noqa: ARG002
        frame: str,
        max_retry_time: float = DEFAULT_MAX_RETRY_TIME_SECONDS,  # noqa: ARG002
    ) -> None:
        if self.control_at_command_error is not None:
            raise self.control_at_command_error

        self.at_command_frames.append(frame)

    async def inverter_list(
        self,
        max_retry_time: float = DEFAULT_MAX_RETRY_TIME_SECONDS,  # noqa: ARG002
    ) -> list[dict]:
        return []

    async def inverter_details(
        self,
        inverter_sn: str,  # noqa: ARG002
        max_retry_time: float = DEFAULT_MAX_RETRY_TIME_SECONDS,  # noqa: ARG002
    ) -> dict:
        if self.inverter_details_error is not None:
            raise self.inverter_details_error

        return self.inverter_details_response
