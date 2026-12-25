from typing import Protocol

DEFAULT_MAX_RETRY_TIME_SECONDS = 30.0


class SolisCloudControlApiProtocol(Protocol):
    async def read(
        self,
        inverter_sn: str,
        cid: int,
        max_retry_time: float = DEFAULT_MAX_RETRY_TIME_SECONDS,
    ) -> str: ...

    async def read_registers(
        self,
        inverter_sn: str,
        addr: int,
        function_code: str = "03",
        register_number: int = 1,
        max_retry_time: float = DEFAULT_MAX_RETRY_TIME_SECONDS,
    ) -> list[int]: ...

    async def read_batch(
        self,
        inverter_sn: str,
        cids: list[int],
        max_retry_time: float = DEFAULT_MAX_RETRY_TIME_SECONDS,
    ) -> dict[int, str]: ...

    async def control(
        self,
        inverter_sn: str,
        cid: int,
        value: str,
        old_value: str | None = None,
        max_retry_time: float = DEFAULT_MAX_RETRY_TIME_SECONDS,
    ) -> None: ...

    async def control_at_command(
        self,
        inverter_sn: str,
        frame: str,
        max_retry_time: float = DEFAULT_MAX_RETRY_TIME_SECONDS,
    ) -> None: ...

    async def inverter_list(
        self,
        max_retry_time: float = DEFAULT_MAX_RETRY_TIME_SECONDS,
    ) -> list[dict]: ...

    async def inverter_details(
        self,
        inverter_sn: str,
        max_retry_time: float = DEFAULT_MAX_RETRY_TIME_SECONDS,
    ) -> dict: ...
