"""Diagnostics : réglages et fiches des piles, sans noms ni identifiants d'entités."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from . import BatteryBriefConfigEntry
from .const import VERSION


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: BatteryBriefConfigEntry
) -> dict[str, Any]:
    runtime = entry.runtime_data
    batteries = []
    for index, rid in enumerate(runtime.records, start=1):
        view = runtime.battery_view(rid)
        batteries.append(
            {
                "index": index,
                "integration": view["integration"],
                "kind": view["kind"],
                "level": view["level"],
                "status": view["status"],
                "threshold": view["threshold"],
                "threshold_locked": view["threshold_locked"],
                "biased": view["biased"],
                "proposal": view["proposal"],
                "excluded": view["excluded"],
                "excluded_auto": view["excluded_auto"],
                "questions": view["questions"],
                "cycle": view["cycle"],
                "cycles": len(view["cycles"]),
                "rate": view["rate"],
                "suspect": view["suspect"],
            }
        )
    return {
        "version": VERSION,
        "settings": {
            "default_threshold": runtime.default_threshold,
            "unavailable_hours": runtime.unavailable_hours,
            "admin_target_set": runtime.admin_target is not None,
        },
        "alerts": sorted(key.split(":")[0] for key in runtime.alerts()),
        "batteries": batteries,
    }
