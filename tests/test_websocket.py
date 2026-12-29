"""Commandes WebSocket du panneau."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from .conftest import setup_entry


async def _client(hass: HomeAssistant, hass_ws_client):
    assert await async_setup_component(hass, "websocket_api", {})
    return await hass_ws_client(hass)


async def test_not_loaded(hass: HomeAssistant, hass_ws_client) -> None:
    client = await _client(hass, hass_ws_client)
    for message in (
        {"type": "battery_brief/list"},
        {"type": "battery_brief/set", "battery": "x", "threshold": 20},
        {"type": "battery_brief/answer", "battery": "x", "question": "new", "answer": "yes"},
        {"type": "battery_brief/answer_new", "new": []},
    ):
        # Les commandes ne sont enregistrées qu'au chargement de l'intégration.
        await client.send_json_auto_id(message)
        response = await client.receive_json()
        assert not response["success"]


async def test_commands(hass: HomeAssistant, hass_ws_client, add_battery) -> None:
    client = await _client(hass, hass_ws_client)
    door = add_battery("door", "40")
    add_battery("window", "90")
    entry = await setup_entry(hass)
    rid = entry.runtime_data._rid_for(door)

    await client.send_json_auto_id({"type": "battery_brief/list"})
    result = (await client.receive_json())["result"]
    assert result["settings"]["threshold_min"] == 10
    assert result["settings"]["threshold_max"] == 30
    assert [b["name"] for b in result["batteries"]] == ["door", "window"]
    assert result["batteries"][0]["questions"] == ["new"]

    async def send(message: dict) -> dict:
        await client.send_json_auto_id(message)
        return await client.receive_json()

    response = await send({"type": "battery_brief/set", "battery": rid, "threshold": 25})
    assert response["success"]
    assert response["result"]["batteries"][0]["threshold_own"] == 25
    response = await send({"type": "battery_brief/set", "battery": rid, "threshold": 50})
    assert response["error"]["code"] == "threshold_out_of_range"
    response = await send({"type": "battery_brief/set", "battery": "nope", "threshold": 20})
    assert response["error"]["code"] == "unknown_battery"
    response = await send(
        {"type": "battery_brief/set", "battery": rid, "excluded": True, "autonomy_months": 24}
    )
    door_view = next(b for b in response["result"]["batteries"] if b["id"] == rid)
    assert door_view["excluded"] and door_view["autonomy_months"] == 24
    await send({"type": "battery_brief/set", "battery": rid, "excluded": None})

    response = await send({"type": "battery_brief/answer_new", "new": [rid]})
    assert response["success"]
    assert entry.runtime_data.records[rid]["cycle"]["partial"] is False

    response = await send(
        {"type": "battery_brief/answer", "battery": rid, "question": "derogation", "answer": "yes"}
    )
    assert response["error"]["code"] == "invalid_answer"
    response = await send(
        {"type": "battery_brief/answer", "battery": "nope", "question": "new", "answer": "yes"}
    )
    assert response["error"]["code"] == "unknown_battery"
    response = await send(
        {"type": "battery_brief/answer", "battery": rid, "question": "replaced", "answer": "no"}
    )
    assert response["success"]

    entry.runtime_data.records[rid]["derogation"] = {"threshold": 45, "confirmed": "2026-12-01"}
    response = await send({"type": "battery_brief/set", "battery": rid, "threshold": 20})
    assert response["error"]["code"] == "threshold_locked"

    await send({"type": "battery_brief/hub_status"})
    assert await hass.config_entries.async_unload(entry.entry_id)
    response = await send({"type": "battery_brief/list"})
    assert response["error"]["code"] == "not_loaded"
    for message in (
        {"type": "battery_brief/set", "battery": rid, "threshold": 20},
        {"type": "battery_brief/answer", "battery": rid, "question": "new", "answer": "yes"},
        {"type": "battery_brief/answer_new", "new": []},
    ):
        assert (await send(message))["error"]["code"] == "not_loaded"


async def test_unknown_question_rejected(hass: HomeAssistant, add_battery) -> None:
    door = add_battery("door", "40")
    entry = await setup_entry(hass)
    runtime = entry.runtime_data
    import pytest  # noqa: PLC0415

    with pytest.raises(ValueError):
        await runtime.async_answer(runtime._rid_for(door), "other", "yes")
