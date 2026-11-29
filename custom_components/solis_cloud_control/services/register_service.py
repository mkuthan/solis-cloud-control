from typing import TYPE_CHECKING

from custom_components.solis_cloud_control.api.solis_api_error import SolisCloudControlApiError
from custom_components.solis_cloud_control.domain.remote_dispatch import (
    HOLDING_COUNT,
    HOLDING_START,
    DispatchCapabilities,
    RemoteDispatch,
    apply_writes,
    encode_changes,
    encode_start,
    encode_stop,
    holding_from_registers,
)
from custom_components.solis_cloud_control.utils.modbus import build_write_registers_frame, to_u16

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from custom_components.solis_cloud_control.api.solis_api_protocol import SolisCloudControlApiProtocol
    from custom_components.solis_cloud_control.domain.remote_dispatch import RegisterWrite
    from custom_components.solis_cloud_control.inverters.inverter import Inverter


class RegisterServiceError(Exception):
    pass


class RegisterService:
    _HOLDING_FUNCTION_CODE = "03"
    _READ_MAX_RETRY_TIME_SECONDS = 60

    def __init__(self, api_client: SolisCloudControlApiProtocol, inverter: Inverter) -> None:
        self._api_client = api_client
        self._inverter = inverter
        info = inverter.info
        self._capabilities = DispatchCapabilities(
            supported=info.is_remote_dispatch_enabled,
            version=info.remote_dispatch_version if info.is_remote_dispatch_enabled else None,
        )
        self._registers: dict[int, int | None] = {}

    async def read_all(self) -> RemoteDispatch | None:
        """Read Remote Dispatch holding registers; None when unsupported or the layout is unknown."""
        self._registers = await self._read_holding()
        return self._decode()

    async def update(self, edit: Callable[[RemoteDispatch], RemoteDispatch]) -> RemoteDispatch:
        before, holding = self._require_state()
        return await self._write(encode_changes(before, edit(before), holding))

    async def start(self) -> RemoteDispatch:
        before, holding = self._require_state()
        return await self._write([encode_start(before, holding)])

    async def stop(self) -> RemoteDispatch:
        _, holding = self._require_state()
        return await self._write([encode_stop(holding)])

    def _decode(self) -> RemoteDispatch | None:
        return RemoteDispatch.from_registers(self._registers, self._capabilities)

    def _require_state(self) -> tuple[RemoteDispatch, list[int]]:
        dispatch = self._decode()
        holding = holding_from_registers(self._registers)
        if dispatch is None or holding is None:
            raise RegisterServiceError("Remote Dispatch state is not available")
        return dispatch, holding

    async def _write(self, writes: Sequence[RegisterWrite]) -> RemoteDispatch:
        if writes:
            await self._send(writes)
            self._registers = apply_writes(self._registers, writes)
        dispatch = self._decode()
        assert dispatch is not None  # the cache was complete when the writes were encoded
        return dispatch

    async def _read_holding(self) -> dict[int, int | None]:
        inverter = self._inverter
        if inverter.remote_dispatch_master is None:
            return {}

        serial_number = inverter.info.serial_number
        try:
            holding_words = await self._api_client.read_registers(
                serial_number,
                HOLDING_START,
                function_code=self._HOLDING_FUNCTION_CODE,
                register_number=HOLDING_COUNT,
                max_retry_time=self._READ_MAX_RETRY_TIME_SECONDS,
            )
        except SolisCloudControlApiError as error:
            raise RegisterServiceError(str(error)) from error

        return {HOLDING_START + offset: to_u16(word) for offset, word in enumerate(holding_words)}

    async def _send(self, writes: Sequence[RegisterWrite]) -> None:
        serial_number = self._inverter.info.serial_number
        for write in writes:
            frame = build_write_registers_frame(write.address, write.words)
            try:
                await self._api_client.control_at_command(serial_number, frame)
            except SolisCloudControlApiError as error:
                raise RegisterServiceError(str(error)) from error
