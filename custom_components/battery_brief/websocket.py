"""Commandes WebSocket du panneau, réservées aux administrateurs."""

from __future__ import annotations

from typing import Any

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
import voluptuous as vol

from .const import (
    DOMAIN,
    QUESTION_DEROGATION,
    QUESTION_NEW,
    QUESTION_REPLACED,
    THRESHOLD_MAX,
    THRESHOLD_MIN,
)
from .model import ThresholdLocked, ThresholdOutOfRange
from .runtime import ANSWERS, BatteryBriefRuntime, UnknownBattery

WS_LIST = f"{DOMAIN}/list"
WS_SET = f"{DOMAIN}/set"
WS_ANSWER = f"{DOMAIN}/answer"
WS_ANSWER_NEW = f"{DOMAIN}/answer_new"


@callback
def async_register(hass: HomeAssistant) -> None:
    if hass.data.get(f"{DOMAIN}_ws"):
        return
    for command in (ws_list, ws_set, ws_answer, ws_answer_new):
        websocket_api.async_register_command(hass, command)
    hass.data[f"{DOMAIN}_ws"] = True


def _runtime(hass: HomeAssistant) -> BatteryBriefRuntime | None:
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    return entries[0].runtime_data if entries else None


def list_payload(runtime: BatteryBriefRuntime) -> dict[str, Any]:
    views = [runtime.battery_view(rid) for rid in runtime.records]
    views.sort(key=lambda v: (v["excluded"], v["level"] is None, v["level"] or 0, v["name"]))
    return {
        "settings": {
            "default_threshold": runtime.default_threshold,
            "threshold_min": THRESHOLD_MIN,
            "threshold_max": THRESHOLD_MAX,
            "unavailable_hours": runtime.unavailable_hours,
            "admin_target": runtime.admin_target,
        },
        "batteries": views,
    }


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): WS_LIST})
@callback
def ws_list(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    if (runtime := _runtime(hass)) is None:
        connection.send_error(msg["id"], "not_loaded", "Battery Brief is not loaded")
        return
    connection.send_result(msg["id"], list_payload(runtime))


_OPTIONAL_INT = vol.Any(None, vol.Coerce(int))


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_SET,
        vol.Required("battery"): str,
        vol.Optional("threshold"): _OPTIONAL_INT,
        vol.Optional("excluded"): vol.Any(None, bool),
        vol.Optional("autonomy_months"): vol.Any(None, vol.All(vol.Coerce(int), vol.Range(1, 240))),
    }
)
@websocket_api.async_response
async def ws_set(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    if (runtime := _runtime(hass)) is None:
        connection.send_error(msg["id"], "not_loaded", "Battery Brief is not loaded")
        return
    changes = {key: msg[key] for key in ("threshold", "excluded", "autonomy_months") if key in msg}
    try:
        await runtime.async_set(msg["battery"], **changes)
    except UnknownBattery:
        connection.send_error(msg["id"], "unknown_battery", "Unknown battery")
        return
    except ThresholdLocked:
        connection.send_error(
            msg["id"], "threshold_locked", "Threshold locked by a confirmed derogation"
        )
        return
    except ThresholdOutOfRange:
        connection.send_error(
            msg["id"],
            "threshold_out_of_range",
            f"Threshold must be between {THRESHOLD_MIN} and {THRESHOLD_MAX}",
        )
        return
    connection.send_result(msg["id"], list_payload(runtime))


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_ANSWER,
        vol.Required("battery"): str,
        vol.Required("question"): vol.In([QUESTION_NEW, QUESTION_REPLACED, QUESTION_DEROGATION]),
        vol.Required("answer"): str,
    }
)
@websocket_api.async_response
async def ws_answer(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    if (runtime := _runtime(hass)) is None:
        connection.send_error(msg["id"], "not_loaded", "Battery Brief is not loaded")
        return
    if msg["answer"] not in ANSWERS[msg["question"]]:
        connection.send_error(msg["id"], "invalid_answer", "Invalid answer")
        return
    try:
        await runtime.async_answer(msg["battery"], msg["question"], msg["answer"])
    except UnknownBattery:
        connection.send_error(msg["id"], "unknown_battery", "Unknown battery")
        return
    connection.send_result(msg["id"], list_payload(runtime))


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): WS_ANSWER_NEW, vol.Required("new"): [str]})
@websocket_api.async_response
async def ws_answer_new(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    if (runtime := _runtime(hass)) is None:
        connection.send_error(msg["id"], "not_loaded", "Battery Brief is not loaded")
        return
    await runtime.async_answer_new(msg["new"])
    connection.send_result(msg["id"], list_payload(runtime))
