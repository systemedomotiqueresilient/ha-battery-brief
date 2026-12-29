"""Diagnostics : pas de nom d'appareil ni d'identifiant d'entité."""

from __future__ import annotations

import json

from homeassistant.core import HomeAssistant

from custom_components.battery_brief.diagnostics import async_get_config_entry_diagnostics

from .conftest import setup_entry


async def test_diagnostics(hass: HomeAssistant, ha_deps, add_battery) -> None:
    add_battery("secret_room", "12")
    entry = await setup_entry(hass)
    data = await async_get_config_entry_diagnostics(hass, entry)
    assert data["settings"] == {
        "default_threshold": 15,
        "unavailable_hours": 24,
        "admin_target_set": True,
    }
    assert data["alerts"] == ["low"]
    assert data["batteries"][0]["index"] == 1
    dumped = json.dumps(data)
    assert "secret_room" not in dumped
    assert "notify.mobile_app_phone" not in dumped
