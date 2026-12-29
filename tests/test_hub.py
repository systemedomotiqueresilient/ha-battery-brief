"""Hub SDR : copie du socle, inscription de Battery Brief, état de la vue d'ensemble."""

from __future__ import annotations

from datetime import timedelta
import hashlib
from pathlib import Path

from homeassistant.components.frontend import DATA_PANELS
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.battery_brief import hub, hub_sdr
from custom_components.battery_brief.repairs import async_create_fix_flow

from .conftest import setup_entry

HUB_DIR = Path(__file__).parents[1] / "custom_components/battery_brief/hub_sdr"

# Empreintes publiées dans ha-sdr (CHANGELOG_hub_sdr.md, version 0.3.4, main 2ffc126).
HUB_SDR_VERSION = "0.3.4"
HUB_SDR_SHA256 = {
    "__init__.py": "ddf15098569b60ae1925e2221de6e574d5dbb1e69400c9375cab9a86df34a5c3",
    "www/hub-sdr-panel.js": "48ef98ad5a51db10d0d2417807840cfb269807ca5d452929b703e791ee185455",
    "www/companion.html": "8ebef3d88d26ac17eab585688242b03fd0f39d3c8fe0e4f60610386c3a2544d0",
    "www/qrcode-generator.mjs": "ea91d7118a5395289170da848b7c6758b996163bfbccf312591ab65a4911b7c0",
    "www/grouping_fr.svg": "74a5ad2ea72f034fab66413fbbc14d3c2fa5b440c8b547b45f6f84e7e2e1b121",
    "www/grouping_en.svg": "7fbb14efa8b897d9a44223e24ed16af3aa63292776762a6c958fafb42ab2e4ac",
}


async def _settle(hass: HomeAssistant) -> None:
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=5))
    await hass.async_block_till_done()


def test_hub_sdr_copied_unchanged() -> None:
    """Le socle est copié tel quel depuis ha-sdr : aucun fichier ajouté ni modifié."""
    assert hub_sdr.HUB_CORE_VERSION == HUB_SDR_VERSION
    found = {
        str(path.relative_to(HUB_DIR)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in HUB_DIR.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    }
    assert found == HUB_SDR_SHA256


def test_descriptor() -> None:
    desc = hub.descriptor()
    assert desc["legacy_url"] == "battery-brief"
    assert desc["element"] == "battery-brief-panel"
    assert desc["icon"] == "mdi:battery-heart-variant"
    assert desc["module_url"].startswith("/battery_brief_static/battery-brief-panel.js?v=")
    assert desc["admin_only"] is True
    assert desc["config_panel"] is False  # options flow : la roue dentée l'ouvre
    assert [s["id"] for s in desc["sections"]] == ["batteries", "alerts", "history"]
    assert {c["id"] for c in desc["complements"]} == {"battery_notes", "battery_state_card"}
    assert all(s["id"] != "about" and s["id"] != "complements" for s in desc["sections"])


async def test_alone_keeps_its_menu_entry(hass: HomeAssistant, ha_deps) -> None:
    entry = await setup_entry(hass)
    await _settle(hass)
    panel = hass.data[DATA_PANELS]["battery-brief"]
    assert panel.sidebar_title == "Battery Brief"
    assert panel.sidebar_icon == "mdi:battery-heart-variant"
    assert panel.require_admin is True
    assert "hub-sdr" not in hass.data[DATA_PANELS]
    assert await hass.config_entries.async_unload(entry.entry_id)
    await _settle(hass)
    assert "battery-brief" not in hass.data[DATA_PANELS]


async def test_grouping_with_a_sister(hass: HomeAssistant, ha_deps) -> None:
    hass.config.language = "fr"
    await setup_entry(hass)
    sister = MockConfigEntry(domain="partition_map")
    await hub_sdr.async_register_brick(
        hass,
        sister,
        {"domain": "partition_map", "title": "Partition Map", "legacy_url": "partition-map"},
    )
    await _settle(hass)
    issue_owner = next(
        domain
        for domain in ("battery_brief", "partition_map")
        if ir.async_get(hass).async_get_issue(domain, "hub_sdr_grouping")
    )
    flow = await async_create_fix_flow(hass, "hub_sdr_grouping", None)
    flow.hass = hass
    flow.handler = issue_owner
    flow.issue_id = "hub_sdr_grouping"
    result = await flow.async_step_confirm({})
    assert result["type"] == "create_entry"
    await _settle(hass)
    assert hass.data[DATA_PANELS]["hub-sdr"].sidebar_title == "Hub SDR"


async def test_status_levels(hass: HomeAssistant, ha_deps, add_battery, freezer) -> None:
    hass.config.language = "fr"
    assert hub.hub_status(hass, None) == {"state": "todo", "text": "Recherche des piles"}
    entry = await setup_entry(hass)
    assert hub.hub_status(hass, entry) == {"state": "ok", "text": "Aucune pile trouvée"}

    door = add_battery("door", "42.5")
    window = add_battery("window", "90")
    await _settle(hass)
    runtime = entry.runtime_data
    assert hub.hub_status(hass, entry) == {"state": "todo", "text": "2 question(s) en attente"}
    await runtime.async_answer_new([])
    assert hub.hub_status(hass, entry) == {
        "state": "ok",
        "text": "2 piles, la plus faible à 42,5 %",
    }

    runtime.records[runtime._rid_for(window)]["biased"] = {"extinction": 40, "at": "x"}
    assert hub.hub_status(hass, entry) == {"state": "warning", "text": "1 appareil(s) à surveiller"}

    hass.states.async_set(window, "unavailable")
    await hass.async_block_till_done()
    freezer.tick(timedelta(hours=25))
    assert hub.hub_status(hass, entry) == {
        "state": "error",
        "text": "1 appareil(s) muet(s) depuis plus de 24 h",
    }
    hass.states.async_set(door, "10", {"device_class": "battery"})
    await hass.async_block_till_done()
    assert hub.hub_status(hass, entry) == {"state": "error", "text": "1 pile(s) basse(s)"}


async def test_status_binary_only(hass: HomeAssistant, ha_deps, add_battery) -> None:
    hass.config.language = "en"
    add_battery("flag", "off", domain="binary_sensor", unit=None)
    entry = await setup_entry(hass)
    await entry.runtime_data.async_answer_new([])
    assert hub.hub_status(hass, entry) == {"state": "ok", "text": "1 batteries tracked"}
