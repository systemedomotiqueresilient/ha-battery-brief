"""Battery Brief : toutes les piles de Home Assistant, sur une seule page."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from . import hub, hub_sdr, websocket
from .const import DOMAIN, STATIC_URL
from .runtime import BatteryBriefRuntime

PLATFORMS: list[Platform] = [Platform.SENSOR]

FRONTEND_DIR = Path(__file__).parent / "frontend"

type BatteryBriefConfigEntry = ConfigEntry[BatteryBriefRuntime]


async def async_setup_entry(hass: HomeAssistant, entry: BatteryBriefConfigEntry) -> bool:
    """Charge les fiches, découvre les piles, pose la page et les capteurs."""
    runtime = BatteryBriefRuntime(hass, entry)
    await runtime.async_load()
    entry.runtime_data = runtime

    await _async_register_frontend(hass)
    websocket.async_register(hass)
    # Hub SDR : la page est posée par le socle commun, à l'adresse /battery-brief
    # tant que Battery Brief est seule, puis dans le hub (/hub-sdr).
    await hub.async_register(hass, entry)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await runtime.async_start()
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Options modifiées (seuil, délai, téléphone admin) : on recharge."""
    hass.config_entries.async_schedule_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: BatteryBriefConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_stop()
        await hub_sdr.async_unregister_brick(hass, entry)
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Suppression définitive : fiches effacées, brique retirée du hub."""
    await BatteryBriefRuntime(hass, entry).async_remove()
    await hub_sdr.async_remove_brick(hass, entry)


async def _async_register_frontend(hass: HomeAssistant) -> None:
    """Sert le JavaScript de la page. Le panneau lui-même est posé par le Hub SDR."""
    if not hass.data.get(f"{DOMAIN}_static"):
        await hass.http.async_register_static_paths(
            [StaticPathConfig(STATIC_URL, str(FRONTEND_DIR), cache_headers=False)]
        )
        hass.data[f"{DOMAIN}_static"] = True
