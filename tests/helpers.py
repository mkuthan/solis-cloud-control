from collections.abc import Awaitable, Callable, Sequence
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from homeassistant.const import Platform
    from homeassistant.core import HomeAssistant, State

    from tests.fakes import FakeSolisApiClient

type SetData = Callable[[dict[int, str | None]], Awaitable[None]]

type SetRegisters = Callable[[dict[int, int | None]], Awaitable[None]]

type GetEntityId = Callable[[Platform, str], str]


def ensure[T](value: T | None) -> T:
    assert value is not None
    return value


def get_state(hass: HomeAssistant, entity_id: str) -> State:
    state = hass.states.get(entity_id)
    assert state is not None, f"entity '{entity_id}' is not registered"
    return state


def assert_registers(api_client: FakeSolisApiClient, address: int, words: Sequence[int]) -> None:
    assert [api_client.registers.get(address + offset) for offset in range(len(words))] == list(words)


def assert_control(
    api_client: FakeSolisApiClient,
    cid: int,
    value: str,
    old_value: str | None = None,
) -> None:
    assert api_client.cids[cid] == value
    if old_value is not None:
        assert api_client.cids_old[cid] == old_value
