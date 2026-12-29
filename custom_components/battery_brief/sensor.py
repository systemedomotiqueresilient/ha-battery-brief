"""Capteurs : téléphone admin, synthèse des piles et âge de chaque pile."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import BatteryBriefConfigEntry, model
from .admin_phone import (
    ADMIN_TARGET_SUFFIX,
    CONF_ADMIN_NOTIFY_TARGET,
    admin_sensor_attributes,
    normalize_target,
)
from .const import DOMAIN, NAME, SIGNAL_UPDATED, VERSION
from .runtime import BatteryBriefRuntime

PARALLEL_UPDATES = 0


def device_info(entry_id: str) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, entry_id)},
        name=NAME,
        entry_type=DeviceEntryType.SERVICE,
        manufacturer="SDR - Système Domotique Résilient",
        sw_version=VERSION,
    )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BatteryBriefConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    runtime = entry.runtime_data
    async_add_entities(
        [
            AdminNotifyTargetSensor(entry),
            LowBatteriesSensor(entry),
            UnavailableBatteriesSensor(entry),
            PendingQuestionsSensor(entry),
            WeakestBatterySensor(entry),
        ]
    )

    known: dict[str, BatteryAgeSensor] = {}

    @callback
    def _sync_batteries() -> None:
        """Un capteur « âge de la pile » par pile à niveau ; retrait des piles disparues."""
        new = [
            BatteryAgeSensor(entry, rid)
            for rid, rec in runtime.records.items()
            if rec["kind"] == model.KIND_LEVEL and rid not in known
        ]
        for entity in new:
            known[entity.rid] = entity
        if new:
            async_add_entities(new)
        registry = er.async_get(hass)
        for rid in [rid for rid in known if rid not in runtime.records]:
            entity = known.pop(rid)
            if entity_id := registry.async_get_entity_id("sensor", DOMAIN, entity.unique_id):
                registry.async_remove(entity_id)

    _sync_batteries()
    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_UPDATED, _sync_batteries))


class AdminNotifyTargetSensor(SensorEntity):
    """Cible de notification de l'administrateur (convention commune SDR)."""

    _attr_has_entity_name = True
    _attr_translation_key = "admin_notify_target"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_should_poll = False

    def __init__(self, entry: BatteryBriefConfigEntry) -> None:
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}{ADMIN_TARGET_SUFFIX}"
        self._attr_device_info = device_info(entry.entry_id)

    @property
    def _target(self) -> str | None:
        return normalize_target(self._entry.data.get(CONF_ADMIN_NOTIFY_TARGET))

    @property
    def native_value(self) -> str | None:
        return self._target

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return admin_sensor_attributes(self._target)


class _RuntimeSensor(SensorEntity):
    """Capteur mis à jour à chaque changement des piles (signal interne)."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _key: str = ""

    def __init__(self, entry: BatteryBriefConfigEntry) -> None:
        self._runtime: BatteryBriefRuntime = entry.runtime_data
        self._attr_unique_id = f"{entry.entry_id}_{self._key}"
        self._attr_translation_key = self._key
        self._attr_device_info = device_info(entry.entry_id)

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(self.hass, SIGNAL_UPDATED, self.async_write_ha_state)
        )


class LowBatteriesSensor(_RuntimeSensor):
    _key = "low_batteries"
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> int:
        return len(self._runtime.summary()["low"])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"devices": self._runtime.summary()["low"]}


class UnavailableBatteriesSensor(_RuntimeSensor):
    _key = "unavailable_batteries"
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> int:
        return len(self._runtime.summary()["unavailable"])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "devices": self._runtime.summary()["unavailable"],
            "delay_hours": self._runtime.unavailable_hours,
        }


class PendingQuestionsSensor(_RuntimeSensor):
    _key = "pending_questions"

    @property
    def native_value(self) -> int:
        return len(self._runtime.questions())


class WeakestBatterySensor(_RuntimeSensor):
    _key = "weakest_battery"
    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> float | None:
        weakest = self._runtime.summary()["weakest"]
        return None if weakest is None else weakest[0]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        weakest = self._runtime.summary()["weakest"]
        return {"device": None if weakest is None else weakest[1]}


class BatteryAgeSensor(_RuntimeSensor):
    """Âge de la pile en place (cycle en cours), avec les détails en attributs."""

    _key = "battery_age"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.DAYS
    _attr_suggested_display_precision = 0

    def __init__(self, entry: BatteryBriefConfigEntry, rid: str) -> None:
        self.rid = rid
        super().__init__(entry)
        self._attr_unique_id = f"{entry.entry_id}_battery_age_{rid}"
        self._attr_translation_placeholders = {"name": self._runtime.name(rid)}

    @property
    def available(self) -> bool:
        return self.rid in self._runtime.records

    @property
    def native_value(self) -> float | None:
        if not self.available:
            return None
        return self._runtime.battery_view(self.rid)["cycle"]["days"]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if not self.available:
            return {}
        view = self._runtime.battery_view(self.rid)
        return {
            "source": view["entity_id"],
            "battery_level": view["level"],
            "threshold": view["threshold"],
            "status": view["status"],
            "excluded": view["excluded"],
            "first_cycle_partial": view["cycle"]["partial"],
            "drain_rate_per_day": view["rate"],
            "days_left": view["days_left"],
            "suspect": view["suspect"],
            "biased_reading": view["biased"] is not None,
            "previous_cycles_days": [c["days"] for c in view["cycles"]],
        }
