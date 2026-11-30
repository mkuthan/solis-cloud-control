import asyncio
import logging
import os

import aiohttp

from custom_components.solis_cloud_control.api.solis_api_client import SolisCloudControlApiClient
from custom_components.solis_cloud_control.const import API_BASE_URL
from custom_components.solis_cloud_control.domain import remote_dispatch
from custom_components.solis_cloud_control.inverters.inverter import InverterInfo
from custom_components.solis_cloud_control.utils.modbus import to_u16

#
# uv run -m scripts.remote_dispatch_tester
#
if __name__ == "__main__":
    logging.basicConfig(level=logging.DEBUG)

    api_key = os.environ.get("SOLIS_API_KEY", "your_api_key")
    api_secret = os.environ.get("SOLIS_API_SECRET", "your_api_secret")
    inverter_sn = os.environ.get("SOLIS_INVERTER_SN", "your_inverter_sn")

    async def _run_script() -> None:
        async with aiohttp.ClientSession() as session:
            client = SolisCloudControlApiClient(
                base_url=API_BASE_URL,
                api_key=api_key,
                api_token=api_secret,
                session=session,
            )

            signature, raw_version = await client.read_registers(
                inverter_sn,
                34502,
                function_code="04",
                register_number=2,
            )

            if to_u16(signature) != InverterInfo.REMOTE_DISPATCH_MODE:
                print("Remote Dispatch is not supported")
                return

            version = to_u16(raw_version)
            print(f"Version: {version}")
            if version not in remote_dispatch.RemoteDispatch.SUPPORTED_VERSIONS:
                return

            holding_registers = await client.read_registers(
                inverter_sn,
                remote_dispatch.HOLDING_START,
                function_code="03",
                register_number=remote_dispatch.HOLDING_COUNT,
            )
            dispatch = remote_dispatch.RemoteDispatch.from_holding_registers(version, holding_registers)
            for write in dispatch.stop().register_writes():
                await client.control_at_command(inverter_sn, write.to_rtu_frame())

    asyncio.run(_run_script())
