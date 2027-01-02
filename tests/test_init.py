"""Découverte, suivi des états, questions, alertes et cycle de vie de l'entrée."""

from __future__ import annotations

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import entity_registry as er, issue_registry as ir
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.battery_brief.const import DOMAIN
from custom_components.battery_brief.runtime import BatteryBriefRuntime

from .conftest import make_entry, setup_entry


def _rid(runtime: BatteryBriefRuntime, entity_id: str) -> str:
    rid = runtime._rid_for(entity_id)
    assert rid is not None
    return rid


async def _tick(hass: HomeAssistant, freezer: FrozenDateTimeFactory, delta: timedelta) -> None:
    freezer.tick(delta)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def test_discovery_rules(hass: HomeAssistant, ha_deps, add_battery, notifications) -> None:
    door = add_battery("door", "80")
    flag = add_battery("flag", "off", domain="binary_sensor", unit=None)
    add_battery("volts", "3.1", unit="V")  # pas un pourcentage : ignoré
    add_battery("temp", "21", device_class="temperature")  # pas une pile
    phone = add_battery("phone", "60", platform="mobile_app")
    mirror = add_battery("mirror", "80", platform="battery_notes")
    charger = add_battery("vacuum", "90")
    registry = er.async_get(hass)
    vacuum = registry.async_get(charger)
    registry.async_get_or_create(
        "binary_sensor",
        "zha",
        "vacuum_charging",
        device_id=vacuum.device_id,
        original_device_class="battery_charging",
    )
    # Appareil Matter ou Zigbee2MQTT : un niveau en % et un binaire « pile basse »
    smoke = add_battery("smoke", "55")
    registry.async_get_or_create(
        "binary_sensor",
        "zha",
        "smoke_low",
        suggested_object_id="smoke_low",
        device_id=registry.async_get(smoke).device_id,
        original_device_class="battery",
    )
    off = add_battery("off", "50")
    registry.async_update_entity(off, disabled_by=er.RegistryEntryDisabler.USER)

    entry = await setup_entry(hass)
    runtime: BatteryBriefRuntime = entry.runtime_data
    tracked = {rec["entity_id"] for rec in runtime.records.values()}
    assert tracked == {door, flag, phone, mirror, charger, smoke, "binary_sensor.smoke_low"}
    assert runtime.excluded(_rid(runtime, "binary_sensor.smoke_low"))  # doublon du niveau
    assert not runtime.excluded(_rid(runtime, smoke))
    assert runtime.excluded(_rid(runtime, phone))
    assert runtime.excluded(_rid(runtime, mirror))
    assert runtime.excluded(_rid(runtime, charger))
    assert not runtime.excluded(_rid(runtime, door))
    assert runtime.records[_rid(runtime, flag)]["kind"] == "binary"
    # Pas de capteur d'âge pour une pile binaire
    assert hass.states.get("sensor.battery_brief_battery_age_door") is not None
    assert hass.states.get("sensor.battery_brief_pending_questions").state == "3"
    # Une seule réparation groupée pour les piles découvertes
    issue = ir.async_get(hass).async_get_issue(DOMAIN, "new_batteries")
    assert issue is not None and issue.translation_placeholders == {"count": "3"}


async def test_low_battery_notified_once(
    hass: HomeAssistant, ha_deps, add_battery, notifications, freezer
) -> None:
    hass.config.language = "fr"
    door = add_battery("porte", "40")
    entry = await setup_entry(hass)
    runtime: BatteryBriefRuntime = entry.runtime_data
    await runtime.async_answer_new([])
    assert len(notifications) == 1  # question « pile neuve ? »
    assert "1 question(s) en attente" in notifications[0]["message"]

    hass.states.async_set(door, "14", {"device_class": "battery", "unit_of_measurement": "%"})
    await hass.async_block_till_done()
    assert notifications[-1]["message"] == "porte : pile basse (14 %)"
    assert notifications[-1]["data"] == {"tag": DOMAIN, "group": DOMAIN}
    assert hass.states.get("sensor.battery_brief_piles_basses").state == "1"
    assert hass.states.get("sensor.battery_brief_pile_la_plus_faible").state == "14.0"

    hass.states.async_set(door, "13", {"device_class": "battery", "unit_of_measurement": "%"})
    await hass.async_block_till_done()
    await _tick(hass, freezer, timedelta(minutes=20))
    assert len(notifications) == 2  # pas de répétition

    hass.states.async_set(door, "13.5", {"device_class": "battery", "unit_of_measurement": "%"})
    await hass.async_block_till_done()
    view = runtime.battery_view(_rid(runtime, door))
    assert view["status"] == "low" and view["level"] == 13.5


async def test_fast_drain_notified_once_per_cycle(
    hass: HomeAssistant, ha_deps, add_battery, notifications, freezer
) -> None:
    hass.config.language = "fr"
    door = add_battery("porte", "100")
    entry = await setup_entry(hass)
    runtime: BatteryBriefRuntime = entry.runtime_data
    rid = _rid(runtime, door)
    await runtime.async_answer_new([rid])
    attrs = {"device_class": "battery", "unit_of_measurement": "%"}
    freezer.tick(timedelta(hours=19))
    hass.states.async_set(door, "60", attrs)
    await hass.async_block_till_done()
    info = runtime.rate_info(rid)
    assert info["suspect"] == "fast"
    assert info["fast"] == {"points": 40.0, "hours": 19.0}
    assert notifications[-1]["message"] == (
        "porte : pile qui baisse anormalement vite, appareil à surveiller"
    )
    count = len(notifications)
    hass.states.async_set(door, "50", attrs)
    await hass.async_block_till_done()
    await _tick(hass, freezer, timedelta(minutes=20))
    assert len(notifications) == count  # pas de répétition dans le même cycle
    view = runtime.battery_view(rid)
    assert view["suspect"] == "fast" and view["fast"]["points"] == 50.0


async def test_unavailable_and_gateway(
    hass: HomeAssistant, ha_deps, add_battery, notifications, freezer
) -> None:
    hass.config.language = "en"
    ids = [add_battery(f"sensor{i}", "80") for i in range(4)]
    other = add_battery("lonely", "70", platform="zwave_js")
    entry = await setup_entry(hass)
    runtime: BatteryBriefRuntime = entry.runtime_data
    await runtime.async_answer_new([])
    notifications.clear()

    for entity_id in [*ids[:3], other]:
        hass.states.async_set(entity_id, "unavailable")
    await hass.async_block_till_done()
    await _tick(hass, freezer, timedelta(hours=23))
    assert notifications == []
    assert runtime.battery_view(_rid(runtime, other))["status"] == "ok"

    await _tick(hass, freezer, timedelta(hours=2))
    assert len(notifications) == 1
    lines = notifications[0]["message"].split("\n")
    assert "3 devices of Zigbee are not responding: check the gateway" in lines
    assert any(line.startswith("lonely: not responding for 25 h") for line in lines)
    assert hass.states.get("sensor.battery_brief_silent_battery_devices").state == "4"
    assert runtime.alerts().keys() == {"gateway:zha", f"unavailable:{_rid(runtime, other)}"}


async def test_biased_reading_end_to_end(
    hass: HomeAssistant, ha_deps, add_battery, notifications, freezer
) -> None:
    hass.config.language = "fr"
    door = add_battery("porte", "40")
    entry = await setup_entry(hass)
    runtime: BatteryBriefRuntime = entry.runtime_data
    rid = _rid(runtime, door)
    await runtime.async_answer_new([rid])

    hass.states.async_set(door, "unavailable")
    await hass.async_block_till_done()
    await _tick(hass, freezer, timedelta(hours=30))
    hass.states.async_set(door, "100", {"device_class": "battery", "unit_of_measurement": "%"})
    await hass.async_block_till_done()

    issues = ir.async_get(hass)
    replaced = issues.async_get_issue(DOMAIN, f"battery_replaced_{rid}")
    derogation = issues.async_get_issue(DOMAIN, f"threshold_derogation_{rid}")
    assert replaced.translation_placeholders == {
        "name": "porte",
        "before": "40 %",
        "after": "100 %",
    }
    assert derogation.translation_placeholders == {
        "name": "porte",
        "extinction": "40 %",
        "threshold": "45 %",
    }
    assert "2 question(s) en attente" in notifications[-1]["message"]

    await runtime.async_answer(rid, "derogation", "confirm")
    await runtime.async_answer(rid, "replaced", "keep")
    assert issues.async_get_issue(DOMAIN, f"battery_replaced_{rid}") is None
    assert issues.async_get_issue(DOMAIN, f"threshold_derogation_{rid}") is None
    view = runtime.battery_view(rid)
    assert view["threshold"] == 45 and view["threshold_locked"]
    assert view["biased"]["extinction"] == 40
    assert len(view["cycles"]) == 1
    age = hass.states.get("sensor.battery_brief_age_de_la_pile_porte")
    assert age.attributes["biased_reading"] is True
    assert age.attributes["previous_cycles_days"] == [1.2]


async def test_registry_changes(hass: HomeAssistant, ha_deps, add_battery, freezer) -> None:
    door = add_battery("door", "80")
    entry = await setup_entry(hass)
    runtime: BatteryBriefRuntime = entry.runtime_data
    registry = er.async_get(hass)

    new = add_battery("window", "55")
    await _tick(hass, freezer, timedelta(seconds=3))
    rid = _rid(runtime, new)
    assert runtime.records[rid]["last_level"] == 55
    assert hass.states.get("sensor.battery_brief_battery_age_window") is not None

    registry.async_update_entity(door, new_entity_id="sensor.front_door_battery")
    await _tick(hass, freezer, timedelta(seconds=3))
    assert runtime._rid_for("sensor.front_door_battery") is not None

    registry.async_remove(new)
    await _tick(hass, freezer, timedelta(seconds=3))
    assert rid not in runtime.records
    assert registry.async_get("sensor.battery_brief_battery_age_window") is None

    # Une rafale de changements ne lance qu'une découverte
    add_battery("a", "50")
    add_battery("b", "50")
    await _tick(hass, freezer, timedelta(seconds=3))
    assert len(runtime.records) == 3


async def test_text_states_and_unknown_are_ignored(
    hass: HomeAssistant, ha_deps, add_battery
) -> None:
    door = add_battery("door", "unknown")
    entry = await setup_entry(hass)
    runtime: BatteryBriefRuntime = entry.runtime_data
    rid = _rid(runtime, door)
    assert runtime.records[rid]["last_seen"] is None
    hass.states.async_set(door, "full", {"device_class": "battery"})
    await hass.async_block_till_done()
    assert runtime.records[rid]["last_level"] is None
    hass.states.async_set(door, "50", {"device_class": "battery"})
    await hass.async_block_till_done()
    hass.states.async_set(door, "50", {"device_class": "battery", "x": 1})
    await hass.async_block_till_done()
    assert runtime.records[rid]["samples"] == [[runtime.records[rid]["samples"][0][0], 50.0]]
    hass.states.async_set(door, "unavailable")
    hass.states.async_set(door, "unknown")
    await hass.async_block_till_done()
    assert runtime.records[rid]["unavailable_since"] is not None
    hass.states.async_set("sensor.not_tracked", "10")
    await hass.async_block_till_done()


async def test_persistence_unload_and_remove(
    hass: HomeAssistant, ha_deps, add_battery, hass_storage
) -> None:
    door = add_battery("door", "80")
    entry = await setup_entry(hass)
    runtime: BatteryBriefRuntime = entry.runtime_data
    rid = _rid(runtime, door)
    await runtime.async_set(rid, threshold=25)

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert hass_storage[DOMAIN]["data"]["batteries"][rid]["threshold"] == 25

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.runtime_data.records[rid]["threshold"] == 25

    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert DOMAIN not in hass_storage


async def test_no_admin_phone_means_no_notification(
    hass: HomeAssistant, ha_deps, add_battery, notifications
) -> None:
    add_battery("door", "5")
    entry = await setup_entry(hass, make_entry(data={"admin_notify_target": None}))
    assert notifications == []
    assert entry.runtime_data.notified  # mémorisé quand même : pas de rafale plus tard


async def test_options_reload(hass: HomeAssistant, ha_deps, add_battery) -> None:
    add_battery("door", "20")
    entry = await setup_entry(hass)
    assert entry.runtime_data.summary()["low"] == []
    hass.config_entries.async_update_entry(
        entry, options={"default_threshold": 25, "unavailable_hours": 12}
    )
    await hass.async_block_till_done()
    runtime: BatteryBriefRuntime = entry.runtime_data
    assert runtime.default_threshold == 25 and runtime.unavailable_hours == 12
    assert runtime.summary()["low"] == ["door"]


async def test_started_later_rediscovers(
    hass: HomeAssistant, ha_deps, add_battery, freezer
) -> None:
    hass.set_state(CoreState.starting)
    entry = await setup_entry(hass)
    runtime: BatteryBriefRuntime = entry.runtime_data
    assert runtime.records == {}
    add_battery("late", "70")
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await _tick(hass, freezer, timedelta(seconds=3))
    assert len(runtime.records) == 1


async def test_reload_after_start_logs_no_error(
    hass: HomeAssistant, ha_deps, add_battery, caplog
) -> None:
    """Revue du catalogue : recharger après le démarrage ne doit rien journaliser en erreur."""
    hass.set_state(CoreState.starting)
    add_battery("door", "70")
    entry = await setup_entry(hass)
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert "Unable to remove unknown job listener" not in caplog.text
    assert not [r for r in caplog.records if r.levelname in ("ERROR", "CRITICAL")]


async def test_names_and_integration_title(hass: HomeAssistant, ha_deps, add_battery) -> None:
    door = add_battery("door", "80")
    registry = er.async_get(hass)
    lone = registry.async_get_or_create(
        "sensor", "demo", "lone", suggested_object_id="lone", original_device_class="battery"
    )
    hass.states.async_set(lone.entity_id, "50", {"friendly_name": "Lone battery"})
    ghost = registry.async_get_or_create(
        "sensor", "demo", "ghost", suggested_object_id="ghost", original_device_class="battery"
    )
    entry = await setup_entry(hass)
    runtime: BatteryBriefRuntime = entry.runtime_data
    assert runtime.name(_rid(runtime, door)) == "door"
    assert runtime.name(_rid(runtime, lone.entity_id)) == "Lone battery"
    assert runtime.name(_rid(runtime, ghost.entity_id)) == ghost.entity_id
    assert runtime.device_model(_rid(runtime, lone.entity_id)) is None
    assert runtime._integration_name("zha") == "Zigbee"
    assert runtime._integration_name("unknown_platform") == "unknown_platform"
    assert not runtime.auto_excluded(_rid(runtime, lone.entity_id))


async def test_suspect_compared_with_identical_devices(
    hass: HomeAssistant, ha_deps, add_battery, freezer
) -> None:
    fast = add_battery("fast", "100")
    slow = add_battery("slow", "100")
    entry = await setup_entry(hass)
    runtime: BatteryBriefRuntime = entry.runtime_data
    await runtime.async_answer_new([_rid(runtime, fast), _rid(runtime, slow)])
    attrs = {"device_class": "battery", "unit_of_measurement": "%"}
    for day in range(1, 11):
        freezer.tick(timedelta(days=1))
        hass.states.async_set(fast, str(100 - 3 * day), attrs)
        hass.states.async_set(slow, str(100 - day * 0.6), attrs)
        await hass.async_block_till_done()
    info = runtime.rate_info(_rid(runtime, fast))
    assert info["suspect"] == "peers" and info["peers"] == 1
    assert runtime.rate_info(_rid(runtime, slow))["suspect"] is None


async def test_identical_devices_use_reference_when_known(
    hass: HomeAssistant, ha_deps, add_battery, freezer
) -> None:
    """Même modèle affiché mais références différentes : pas comparés (Zigbee2MQTT)."""
    fast = add_battery("fast", "100", model="Contact sensor", model_id="SNZB-04")
    twin = add_battery("twin", "100", model="Contact sensor", model_id="SNZB-04")
    other = add_battery("other", "100", model="Contact sensor", model_id="SNZB-04P")
    entry = await setup_entry(hass)
    runtime: BatteryBriefRuntime = entry.runtime_data
    assert runtime.device_model(_rid(runtime, fast)) == ("Acme", "SNZB-04")
    assert runtime.device_model(_rid(runtime, other)) == ("Acme", "SNZB-04P")
    await runtime.async_answer_new([_rid(runtime, rid) for rid in (fast, twin, other)])
    attrs = {"device_class": "battery", "unit_of_measurement": "%"}
    for day in range(1, 11):
        freezer.tick(timedelta(days=1))
        hass.states.async_set(fast, str(100 - 3 * day), attrs)
        hass.states.async_set(twin, str(100 - 2.5 * day), attrs)
        hass.states.async_set(other, str(100 - day * 0.6), attrs)
        await hass.async_block_till_done()
    # Le SNZB-04P, à la pile bien plus durable, n'entre pas dans la comparaison.
    info = runtime.rate_info(_rid(runtime, fast))
    assert info["peers"] == 1 and info["suspect"] is None
    assert runtime.rate_info(_rid(runtime, other))["peers"] == 0


async def test_other_domain_battery_class_is_ignored(hass: HomeAssistant, ha_deps) -> None:
    other = MockConfigEntry(domain="demo")
    other.add_to_hass(hass)
    er.async_get(hass).async_get_or_create(
        "number", "demo", "n1", original_device_class="battery", config_entry=other
    )
    entry = await setup_entry(hass)
    assert entry.runtime_data.records == {}
