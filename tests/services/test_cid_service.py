from typing import TYPE_CHECKING

import pytest

from custom_components.solis_cloud_control.api.solis_api_error import SolisCloudControlApiError
from custom_components.solis_cloud_control.services.cid_service import CidService, CidServiceError
from tests.helpers import assert_control

if TYPE_CHECKING:
    from custom_components.solis_cloud_control.inverters.inverter import Inverter
    from tests.fakes import FakeSolisApiClient


@pytest.fixture
def cid_service(api_client: FakeSolisApiClient, any_inverter: Inverter) -> CidService:
    return CidService(api_client, any_inverter)


@pytest.fixture
def expected_cids(cid_service: CidService) -> list[int]:
    cids = [*cid_service._read_batch_cids(), *cid_service._read_cids()]
    assert cids
    return cids


async def test_read_all(cid_service: CidService, api_client: FakeSolisApiClient, expected_cids: list[int]) -> None:
    api_client.cids = {cid: f"value_{cid}" for cid in expected_cids}

    data = await cid_service.read_all()

    assert data == {cid: f"value_{cid}" for cid in expected_cids}
    assert api_client.read_batch_max_retry_time == 180
    assert api_client.read_max_retry_time == 60


async def test_read_all_missing_values(cid_service: CidService, expected_cids: list[int]) -> None:
    data = await cid_service.read_all()

    assert data == dict.fromkeys(expected_cids)


async def test_read_all_batch_api_error(cid_service: CidService, api_client: FakeSolisApiClient) -> None:
    any_error = "any error"
    any_api_error = SolisCloudControlApiError(any_error)
    api_client.read_batch_error = any_api_error

    with pytest.raises(CidServiceError) as exc_info:
        await cid_service.read_all()

    assert str(exc_info.value) == any_error
    assert exc_info.value.__cause__ is any_api_error
    assert api_client.read_max_retry_time is None


async def test_read_all_read_api_error(cid_service: CidService, api_client: FakeSolisApiClient) -> None:
    any_error = "any error"
    any_api_error = SolisCloudControlApiError(any_error)
    api_client.read_error = any_api_error

    with pytest.raises(CidServiceError) as exc_info:
        await cid_service.read_all()

    assert str(exc_info.value) == any_error
    assert exc_info.value.__cause__ is any_api_error


async def test_control(cid_service: CidService, api_client: FakeSolisApiClient) -> None:
    any_cid = 123
    any_value = "any_value"
    any_old_value = "any_old_value"

    await cid_service.control(any_cid, any_value, any_old_value)

    assert_control(api_client, any_cid, any_value, any_old_value)


async def test_control_api_error(cid_service: CidService, api_client: FakeSolisApiClient) -> None:
    any_cid = 123
    any_error = "any error"
    any_api_error = SolisCloudControlApiError(any_error)
    api_client.control_error = any_api_error

    with pytest.raises(CidServiceError) as exc_info:
        await cid_service.control(any_cid, "any_value", "any_old_value")

    assert str(exc_info.value) == any_error
    assert exc_info.value.__cause__ is any_api_error
    assert any_cid not in api_client.cids
    assert api_client.cids_old == {}
