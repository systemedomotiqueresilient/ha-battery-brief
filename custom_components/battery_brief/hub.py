"""Inscription de Battery Brief dans le Hub SDR (socle commun hub_sdr).

Le socle (dossier hub_sdr/) est copié à l'identique depuis ha-sdr : ne jamais
le modifier ici. Ce module ne contient que ce qui est propre à Battery Brief :
le descripteur de la brique et son état pour la vue d'ensemble du hub.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
import voluptuous as vol

from . import hub_sdr
from .const import (
    DOMAIN,
    NAME,
    PANEL_COMPONENT,
    PANEL_ICON,
    PANEL_URL_PATH,
    SITE_URL,
    STATIC_URL,
    VERSION,
)

PANEL_JS = "battery-brief-panel.js"
WS_STATUS = f"{DOMAIN}/hub_status"

SECTIONS = [
    {
        "id": "batteries",
        "title": {"fr": "Piles", "en": "Batteries"},
        "icon": "mdi:battery-heart-variant",
    },
    {"id": "alerts", "title": {"fr": "Alertes", "en": "Alerts"}, "icon": "mdi:alert-outline"},
    {"id": "history", "title": {"fr": "Historique", "en": "History"}, "icon": "mdi:history"},
]

COMPLEMENTS = [
    {
        "id": "battery_notes",
        "section": {"fr": "Intégrations utiles", "en": "Useful integrations"},
        "name": "Battery Notes",
        "description": {
            "fr": "Type et nombre de piles de chaque appareil, et date de remplacement.",
            "en": "Battery type and count of each device, and replacement date.",
        },
        "required": False,
        "domain": "battery_notes",
        "repository": "andrew-codechimp/HA-Battery-Notes",
    },
    {
        "id": "battery_state_card",
        "section": {"fr": "Pour tes tableaux de bord", "en": "For your dashboards"},
        "name": "Battery State Card",
        "description": {
            "fr": "Carte Lovelace qui liste les piles avec un dégradé de couleur.",
            "en": "Lovelace card listing batteries with a color gradient.",
        },
        "required": False,
        # Carte Lovelace, pas une intégration : le socle 0.3 ne sait pas encore
        # reconnaître une carte installée, d'où un simple lien « Ouvrir ».
        "url": (
            "https://my.home-assistant.io/redirect/hacs_repository/"
            "?owner=maxwroc&repository=battery-state-card&category=plugin"
        ),
    },
]

STATUS_TEXTS = {
    "fr": {
        "loading": "Recherche des piles",
        "none": "Aucune pile trouvée",
        "low": "{count} pile(s) basse(s)",
        "unavailable": "{count} appareil(s) muet(s) depuis plus de {hours} h",
        "questions": "{count} question(s) en attente",
        "warning": "{count} appareil(s) à surveiller",
        "ok": "{count} piles, la plus faible à {level} %",
        "ok_plain": "{count} piles suivies",
    },
    "en": {
        "loading": "Looking for batteries",
        "none": "No battery found",
        "low": "{count} low battery(ies)",
        "unavailable": "{count} device(s) silent for more than {hours} h",
        "questions": "{count} question(s) waiting",
        "warning": "{count} device(s) to watch",
        "ok": "{count} batteries, the weakest at {level}%",
        "ok_plain": "{count} batteries tracked",
    },
}


def descriptor() -> dict[str, Any]:
    """Descripteur de la brique (contrat hub_sdr_api v1)."""
    return {
        "domain": DOMAIN,
        "title": NAME,
        "icon": PANEL_ICON,
        "legacy_url": PANEL_URL_PATH,
        "element": PANEL_COMPONENT,
        "module_url": f"{STATIC_URL}/{PANEL_JS}?v={VERSION}",
        "admin_only": True,
        # Battery Brief a un options flow : la roue dentée doit continuer à l'ouvrir.
        "config_panel": False,
        "sections": SECTIONS,
        "status_command": WS_STATUS,
        "api": "battery_brief_api v1",
        "version": VERSION,
        # Lien « Fiche de l'intégration » : page du site SDR
        "substack_url": SITE_URL,
        "complements": COMPLEMENTS,
    }


async def async_register(hass: HomeAssistant, entry: ConfigEntry) -> None:
    if not hass.data.get(f"{DOMAIN}_ws_hub"):
        websocket_api.async_register_command(hass, ws_hub_status)
        hass.data[f"{DOMAIN}_ws_hub"] = True
    await hub_sdr.async_register_brick(hass, entry, descriptor())


def hub_status(hass: HomeAssistant, entry: ConfigEntry | None) -> dict[str, str]:
    """État de la carte de Battery Brief dans la vue d'ensemble du hub.

    error : pile basse ou appareil muet depuis plus que le délai ; todo : question
    en attente ; warning : relève biaisée ou appareil suspect ; ok sinon.
    """
    lang = "fr" if str(hass.config.language or "").lower().startswith("fr") else "en"
    s = STATUS_TEXTS[lang]
    runtime = getattr(entry, "runtime_data", None) if entry else None
    if runtime is None:
        return {"state": "todo", "text": s["loading"]}
    summary = runtime.summary()
    if summary["low"]:
        return {"state": "error", "text": s["low"].format(count=len(summary["low"]))}
    if summary["unavailable"]:
        return {
            "state": "error",
            "text": s["unavailable"].format(
                count=len(summary["unavailable"]), hours=runtime.unavailable_hours
            ),
        }
    if summary["questions"]:
        return {"state": "todo", "text": s["questions"].format(count=summary["questions"])}
    watch = [
        rid
        for rid in runtime.active()
        if runtime.records[rid].get("biased") or runtime.rate_info(rid)["suspect"]
    ]
    if watch:
        return {"state": "warning", "text": s["warning"].format(count=len(watch))}
    if not summary["tracked"]:
        return {"state": "ok", "text": s["none"]}
    if summary["weakest"] is not None:
        level = summary["weakest"][0]
        shown = str(int(level)) if float(level).is_integer() else f"{level:.1f}"
        if lang == "fr":
            shown = shown.replace(".", ",")
        return {"state": "ok", "text": s["ok"].format(count=summary["tracked"], level=shown)}
    return {"state": "ok", "text": s["ok_plain"].format(count=summary["tracked"])}


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): WS_STATUS})
@callback
def ws_hub_status(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    connection.send_result(msg["id"], hub_status(hass, entries[0] if entries else None))
