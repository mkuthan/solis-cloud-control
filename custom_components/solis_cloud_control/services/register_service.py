from typing import TYPE_CHECKING

from custom_components.solis_cloud_control.api.solis_api_error import SolisCloudControlApiError
from custom_components.solis_cloud_control.domain.remote_dispatch import (
    HOLDING_COUNT,
    HOLDING_START,
    RemoteDispatch,
)

if TYPE_CHECKING:
    from custom_components.solis_cloud_control.api.solis_api_protocol import SolisCloudControlApiProtocol
    from custom_components.solis_cloud_control.inverters.inverter import Inverter


class RegisterServiceError(Exception):
    pass


class RegisterService:
    _HOLDING_FUNCTION_CODE = "03"
    _READ_MAX_RETRY_TIME_SECONDS = 60

    def __init__(self, api_client: SolisCloudControlApiProtocol, inverter: Inverter) -> None:
        self._api_client = api_client
        self._inverter = inverter

    async def read_remote_dispatch(self) -> RemoteDispatch | None:
        inverter = self._inverter
        info = inverter.info
        version = info.remote_dispatch_version
        if (
            inverter.remote_dispatch_master is None
            or not info.is_remote_dispatch_enabled
            or version not in RemoteDispatch.SUPPORTED_VERSIONS
        ):
            return None

        serial_number = info.serial_number
        try:
            holding_words = await self._api_client.read_registers(
                serial_number,
                HOLDING_START,
                function_code=self._HOLDING_FUNCTION_CODE,
                register_number=HOLDING_COUNT,
                max_retry_time=self._READ_MAX_RETRY_TIME_SECONDS,
            )
            return RemoteDispatch.from_holding_registers(version, holding_words)
        except (SolisCloudControlApiError, ValueError) as error:
            raise RegisterServiceError(str(error)) from error

    async def write_remote_dispatch(self, updated: RemoteDispatch) -> RemoteDispatch:
        serial_number = self._inverter.info.serial_number
        try:
            for write in updated.register_writes():
                await self._api_client.control_at_command(serial_number, write.to_rtu_frame())
        except SolisCloudControlApiError as error:
            raise RegisterServiceError(str(error)) from error
        return updated.as_written()
