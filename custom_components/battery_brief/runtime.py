"""Cœur de Battery Brief dans Home Assistant : découverte, suivi, questions, alertes.

Sources lues : uniquement le registre des entités et des appareils de HA et
l'état des entités (API publiques). Aucune donnée interne d'une autre
intégration n'est lue. Les fiches sont gardées dans .storage/battery_brief
(Store de HA, écrit hors de la boucle d'événements).
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    PERCENTAGE,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import Event, HomeAssistant, State, callback
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from . import model
from .admin_phone import CONF_ADMIN_NOTIFY_TARGET, async_notify_admin
from .const import (
    ANSWER_CONFIRM,
    ANSWER_KEEP,
    ANSWER_NO,
    ANSWER_RANGE,
    ANSWER_REFUSE,
    ANSWER_YES,
    CHECK_INTERVAL,
    CONF_DEFAULT_THRESHOLD,
    CONF_UNAVAILABLE_HOURS,
    DEFAULT_THRESHOLD,
    DEFAULT_UNAVAILABLE_HOURS,
    DOMAIN,
    GATEWAY_MIN,
    GATEWAY_SHARE,
    ISSUE_DEROGATION,
    ISSUE_NEW_BATTERIES,
    ISSUE_REPLACED,
    NAME,
    QUESTION_DEROGATION,
    QUESTION_NEW,
    QUESTION_REPLACED,
    SIGNAL_UPDATED,
    STORE_VERSION,
)

_LOGGER = logging.getLogger(__name__)

BATTERY = "battery"
BATTERY_CHARGING = "battery_charging"
# Intégrations qui recopient la pile d'un autre appareil (doublon) : exclues d'office.
MIRROR_PLATFORMS = frozenset({"battery_notes"})

TEXTS = {
    "fr": {
        "title": "🔋 Battery Brief",
        "low": "{name} : pile basse ({level})",
        "low_binary": "{name} : pile basse",
        "unavailable": "{name} : ne répond plus depuis {hours} h",
        "gateway": "{count} appareils de {integration} ne répondent plus : vérifie la passerelle",
        "questions": "{count} question(s) en attente : ouvre Battery Brief",
        "suspect": "{name} : pile qui baisse anormalement vite, appareil à surveiller",
        "percent": "{value} %",
    },
    "en": {
        "title": "🔋 Battery Brief",
        "low": "{name}: battery low ({level})",
        "low_binary": "{name}: battery low",
        "unavailable": "{name}: not responding for {hours} h",
        "gateway": "{count} devices of {integration} are not responding: check the gateway",
        "questions": "{count} question(s) waiting: open Battery Brief",
        "suspect": "{name}: battery draining abnormally fast, device to watch",
        "percent": "{value}%",
    },
}


class UnknownBattery(KeyError):
    """Pile inconnue de Battery Brief."""


def _lang(hass: HomeAssistant) -> str:
    return "fr" if str(hass.config.language or "").lower().startswith("fr") else "en"


class BatteryBriefRuntime:
    """Toutes les piles suivies, pour une entrée de configuration."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.store: Store[dict[str, Any]] = Store(hass, STORE_VERSION, DOMAIN)
        self.records: dict[str, dict[str, Any]] = {}
        self.notified: list[str] = []
        self._issues: set[str] = set()
        self._unsubs: list[Callable[[], None]] = []
        self._track_unsub: Callable[[], None] | None = None
        self._discover_unsub: Callable[[], None] | None = None
        self._lock = asyncio.Lock()

    # ------------------------------------------------------------------ réglages

    @property
    def default_threshold(self) -> int:
        return int(
            self.entry.options.get(
                CONF_DEFAULT_THRESHOLD,
                self.entry.data.get(CONF_DEFAULT_THRESHOLD, DEFAULT_THRESHOLD),
            )
        )

    @property
    def unavailable_hours(self) -> int:
        return int(
            self.entry.options.get(
                CONF_UNAVAILABLE_HOURS,
                self.entry.data.get(CONF_UNAVAILABLE_HOURS, DEFAULT_UNAVAILABLE_HOURS),
            )
        )

    @property
    def admin_target(self) -> str | None:
        return self.entry.data.get(CONF_ADMIN_NOTIFY_TARGET)

    # ------------------------------------------------------------- démarrage

    async def async_load(self) -> None:
        data = await self.store.async_load() or {}
        self.records = dict(data.get("batteries") or {})
        self.notified = list(data.get("notified") or [])

    async def async_start(self) -> None:
        """Découverte, état actuel des piles, puis écoute des changements."""
        self.discover()
        now = dt_util.utcnow()
        for rid, rec in self.records.items():
            if (state := self.hass.states.get(rec["entity_id"])) is not None:
                self._apply_state(rid, state, now)
        self._retrack()
        self._unsubs.append(
            self.hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, self._on_registry)
        )
        self._unsubs.append(async_track_time_interval(self.hass, self._on_interval, CHECK_INTERVAL))
        # Au démarrage de HA, toutes les intégrations ne sont pas encore chargées :
        # on refait une découverte une fois HA démarré (tout de suite s'il l'est déjà).
        # async_at_started rend une désinscription sûre même après l'événement
        # (remarque de la revue du catalogue).
        self._unsubs.append(async_at_started(self.hass, self._on_started))
        await self.async_refresh()

    async def async_stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        if self._track_unsub:
            self._track_unsub()
            self._track_unsub = None
        if self._discover_unsub:
            self._discover_unsub()
            self._discover_unsub = None
        await self.store.async_save(self._data())

    async def async_remove(self) -> None:
        """Suppression de l'intégration : rien ne reste dans .storage."""
        await self.store.async_remove()

    def _data(self) -> dict[str, Any]:
        return {"batteries": self.records, "notified": self.notified}

    @callback
    def _save(self) -> None:
        self.store.async_delay_save(self._data, 5)

    @callback
    def _on_started(self, _hass: HomeAssistant) -> None:
        self._schedule_discover()

    # ------------------------------------------------------------- découverte

    def discover(self) -> bool:
        """Piles présentes dans le registre des entités. Renvoie True si la liste change."""
        registry = er.async_get(self.hass)
        found: dict[str, tuple[str, str]] = {}
        for entry in registry.entities.values():
            if entry.disabled_by or entry.platform == DOMAIN:
                continue
            if (entry.device_class or entry.original_device_class) != BATTERY:
                continue
            if entry.domain == "sensor":
                if entry.unit_of_measurement not in (PERCENTAGE, None):
                    continue
                found[entry.id] = (entry.entity_id, model.KIND_LEVEL)
            elif entry.domain == "binary_sensor":
                found[entry.id] = (entry.entity_id, model.KIND_BINARY)

        changed = False
        now = dt_util.utcnow()
        for rid, (entity_id, kind) in found.items():
            rec = self.records.get(rid)
            if rec is None:
                self.records[rid] = model.new_record(entity_id, kind, now)
                changed = True
            elif rec["entity_id"] != entity_id:
                rec["entity_id"] = entity_id  # entité renommée : on la suit
                changed = True
        for rid in [rid for rid in self.records if rid not in found]:
            del self.records[rid]  # entité supprimée ou désactivée
            changed = True
        if changed:
            self._save()
        return changed

    @callback
    def _on_registry(self, event: Event) -> None:
        if event.data.get("action") in ("create", "remove", "update"):
            self._schedule_discover()

    @callback
    def _schedule_discover(self) -> None:
        if self._discover_unsub:
            return

        @callback
        def _run(_now: datetime) -> None:
            self._discover_unsub = None
            if self.discover():
                now = dt_util.utcnow()
                for rid, rec in self.records.items():
                    if rec.get("last_seen") is None and (
                        state := self.hass.states.get(rec["entity_id"])
                    ):
                        self._apply_state(rid, state, now)
                self._retrack()
            self.hass.async_create_task(self.async_refresh())

        self._discover_unsub = async_call_later(self.hass, 2, _run)

    @callback
    def _retrack(self) -> None:
        if self._track_unsub:
            self._track_unsub()
        entity_ids = [rec["entity_id"] for rec in self.records.values()]
        self._track_unsub = async_track_state_change_event(self.hass, entity_ids, self._on_state)

    # --------------------------------------------------------------- états

    def _rid_for(self, entity_id: str) -> str | None:
        for rid, rec in self.records.items():
            if rec["entity_id"] == entity_id:
                return rid
        return None

    @callback
    def _on_state(self, event: Event) -> None:
        rid = self._rid_for(event.data["entity_id"])
        new_state: State | None = event.data.get("new_state")
        if rid is None or new_state is None:
            return
        if self._apply_state(rid, new_state, dt_util.utcnow()):
            self._save()
            self.hass.async_create_task(self.async_refresh())

    def _apply_state(self, rid: str, state: State, now: datetime) -> bool:
        """Applique un état ; renvoie True si la fiche a changé."""
        rec = self.records[rid]
        if state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            if rec.get("last_seen") is None or rec.get("unavailable_since"):
                return False
            model.on_unavailable(rec, now)
            return True
        if rec["kind"] == model.KIND_BINARY:
            events = model.on_binary(rec, state.state == STATE_ON, now)
        else:
            try:
                level = float(state.state)
            except ValueError:
                return False
            if rec.get("last_level") == level and not rec.get("unavailable_since"):
                return False
            events = model.on_level(rec, level, now, self.default_threshold, self.unavailable_hours)
        if events:
            _LOGGER.debug("%s : %s", rec["entity_id"], ", ".join(events))
        return True

    @callback
    def _on_interval(self, _now: datetime) -> None:
        self.hass.async_create_task(self.async_refresh())

    # --------------------------------------------------------------- lecture

    def name(self, rid: str) -> str:
        """Nom lisible : celui de l'appareil, sinon celui de l'entité."""
        rec = self.records[rid]
        entry = er.async_get(self.hass).async_get(rec["entity_id"])
        if entry and entry.device_id:
            device = dr.async_get(self.hass).async_get(entry.device_id)
            if device and (device.name_by_user or device.name):
                return str(device.name_by_user or device.name)
        state = self.hass.states.get(rec["entity_id"])
        if state is not None and state.name:
            return str(state.name)
        return rec["entity_id"]

    def _registry_entry(self, rid: str) -> er.RegistryEntry | None:
        return er.async_get(self.hass).async_get(self.records[rid]["entity_id"])

    def platform(self, rid: str) -> str | None:
        entry = self._registry_entry(rid)
        return entry.platform if entry else None

    def device_model(self, rid: str) -> tuple[str, str] | None:
        entry = self._registry_entry(rid)
        if not entry or not entry.device_id:
            return None
        device = dr.async_get(self.hass).async_get(entry.device_id)
        if not device:
            return None
        # La référence (model_id) prime : sous Zigbee2MQTT, « modèle » n'est
        # qu'une description commune à plusieurs produits (« Contact sensor »).
        model = device.model_id or device.model
        if not model:
            return None
        return (str(device.manufacturer or ""), str(model))

    def auto_excluded(self, rid: str) -> bool:
        """Exclus d'office : rechargeables, recopies, et doublons d'un même appareil.

        - téléphones (mobile_app) et appareils qui ont un capteur « en charge » ;
        - capteurs recopiés par Battery Notes ;
        - capteur binaire « pile basse » d'un appareil qui a aussi un niveau en %
          (Matter, Zigbee2MQTT) : le niveau suffit, la pile n'est montrée qu'une fois.
        """
        entry = self._registry_entry(rid)
        if entry is None:
            return False
        if entry.platform == "mobile_app" or entry.platform in MIRROR_PLATFORMS:
            return True
        if not entry.device_id:
            return False
        siblings = er.async_entries_for_device(er.async_get(self.hass), entry.device_id)
        if any(
            (other.device_class or other.original_device_class) == BATTERY_CHARGING
            for other in siblings
        ):
            return True
        if self.records[rid]["kind"] != model.KIND_BINARY:
            return False
        return any(
            other.id in self.records and self.records[other.id]["kind"] == model.KIND_LEVEL
            for other in siblings
        )

    def excluded(self, rid: str) -> bool:
        choice = self.records[rid].get("excluded")
        return self.auto_excluded(rid) if choice is None else bool(choice)

    def active(self) -> list[str]:
        return [rid for rid in self.records if not self.excluded(rid)]

    def rate_info(self, rid: str) -> dict[str, Any]:
        """Vitesse de baisse, appareil suspect et jours restants estimés."""
        rec = self.records[rid]
        rate = model.drain_rate(rec)
        key = self.device_model(rid)
        peers = []
        if key is not None:
            for other in self.active():
                if (
                    other != rid
                    and self.device_model(other) == key
                    and (peer := model.drain_rate(self.records[other])) is not None
                ):
                    peers.append(peer)
        fast = model.fast_drop(rec)
        return {
            "rate": None if rate is None else round(rate, 3),
            "fast": None
            if fast is None
            else {"points": round(fast[0], 1), "hours": round(fast[1], 1)},
            "expected": model.expected_rate(rec),
            "peers": len(peers),
            "suspect": model.suspicion(rec, rate, peers),
            "days_left": model.days_left(rec, rate, self.default_threshold),
        }

    def status(self, rid: str, now: datetime | None = None) -> str:
        return model.status(self.records[rid], now or dt_util.utcnow(), self.unavailable_hours)

    def questions(self) -> list[tuple[str, str]]:
        """Questions en attente (pile, type), piles exclues comprises non."""
        return [
            (rid, question)
            for rid in self.active()
            for question in model.pending_questions(self.records[rid])
        ]

    # -------------------------------------------------------------- actions

    def _require(self, rid: str) -> dict[str, Any]:
        if rid not in self.records:
            raise UnknownBattery(rid)
        return self.records[rid]

    async def async_answer(self, rid: str, question: str, answer: str) -> None:
        rec = self._require(rid)
        now = dt_util.utcnow()
        if question == QUESTION_NEW:
            model.answer_new(rec, answer == ANSWER_YES)
        elif question == QUESTION_REPLACED:
            model.answer_replaced(rec, answer, now)
        elif question == QUESTION_DEROGATION:
            model.answer_derogation(rec, answer, now)
        else:
            raise ValueError(question)
        self._save()
        await self.async_refresh()

    async def async_answer_new(self, new_ids: list[str]) -> None:
        """Réponse groupée à « pile neuve ? » : les piles cochées sont neuves."""
        for rid in self.active():
            rec = self.records[rid]
            if rec.get("question_new"):
                model.answer_new(rec, rid in new_ids)
        self._save()
        await self.async_refresh()

    async def async_set(
        self,
        rid: str,
        *,
        threshold: int | object | None = ...,
        excluded: bool | object | None = ...,
        autonomy_months: int | object | None = ...,
    ) -> None:
        rec = self._require(rid)
        if threshold is not ...:
            model.set_threshold(rec, threshold)  # type: ignore[arg-type]
        if excluded is not ...:
            rec["excluded"] = excluded
        if autonomy_months is not ...:
            rec["autonomy_months"] = autonomy_months
        self._save()
        await self.async_refresh()

    # ----------------------------------------------------- questions et alertes

    async def async_refresh(self) -> None:
        """Réparations, notifications et capteurs à jour."""
        async with self._lock:
            for rec in self.records.values():
                model.recheck_low(rec, self.default_threshold)
            self._sync_issues()
            await self._async_notify()
        async_dispatcher_send(self.hass, SIGNAL_UPDATED)

    def _sync_issues(self) -> None:
        wanted: dict[str, dict[str, Any]] = {}
        new_count = sum(1 for _rid, q in self.questions() if q == QUESTION_NEW)
        if new_count:
            wanted[ISSUE_NEW_BATTERIES] = {
                "translation_key": ISSUE_NEW_BATTERIES,
                "translation_placeholders": {"count": str(new_count)},
                "data": None,
            }
        for rid, question in self.questions():
            if question == QUESTION_NEW:
                continue
            key, placeholders = self.question_placeholders(rid, question)
            prefix = ISSUE_REPLACED if question == QUESTION_REPLACED else ISSUE_DEROGATION
            wanted[f"{prefix}_{rid}"] = {
                "translation_key": key,
                "translation_placeholders": placeholders,
                "data": {"id": rid},
            }
        for issue_id, issue in wanted.items():
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                issue_id,
                is_fixable=True,
                is_persistent=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key=issue["translation_key"],
                translation_placeholders=issue["translation_placeholders"],
                data=issue["data"],
            )
        for issue_id in self._issues - set(wanted):
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
        self._issues = set(wanted)

    def question_placeholders(self, rid: str, question: str) -> tuple[str, dict[str, str]]:
        """Clé de traduction et textes d'une question (réparation et fix flow)."""
        rec = self.records[rid]
        name = self.name(rid)
        pct = TEXTS[_lang(self.hass)]["percent"]
        if question == QUESTION_DEROGATION:
            proposal = rec["proposal"]
            return ISSUE_DEROGATION, {
                "name": name,
                "extinction": pct.format(value=_fmt(proposal["extinction"])),
                "threshold": pct.format(value=proposal["threshold"]),
            }
        change = rec["question_replaced"]
        if change.get("from") is None:
            return f"{ISSUE_REPLACED}_binary", {"name": name}
        return ISSUE_REPLACED, {
            "name": name,
            "before": pct.format(value=_fmt(change["from"])),
            "after": pct.format(value=_fmt(change["to"])),
        }

    def alerts(self, now: datetime | None = None) -> dict[str, str]:
        """Alertes actuelles (clé stable → texte), indisponibilités regroupées par passerelle."""
        now = now or dt_util.utcnow()
        lang = _lang(self.hass)
        texts = TEXTS[lang]
        items: dict[str, str] = {}
        down: dict[str, list[str]] = {}
        per_platform: dict[str, int] = {}
        for rid in self.active():
            rec = self.records[rid]
            platform = self.platform(rid) or "?"
            per_platform[platform] = per_platform.get(platform, 0) + 1
            state = self.status(rid, now)
            if state == model.STATUS_UNAVAILABLE:
                down.setdefault(platform, []).append(rid)
            elif state == model.STATUS_LOW:
                if rec["kind"] == model.KIND_BINARY or rec.get("last_level") is None:
                    items[f"low:{rid}"] = texts["low_binary"].format(name=self.name(rid))
                else:
                    items[f"low:{rid}"] = texts["low"].format(
                        name=self.name(rid),
                        level=texts["percent"].format(value=_fmt(rec["last_level"])),
                    )
        for platform, rids in down.items():
            if len(rids) >= GATEWAY_MIN and len(rids) >= GATEWAY_SHARE * per_platform[platform]:
                items[f"gateway:{platform}"] = texts["gateway"].format(
                    count=len(rids), integration=self._integration_name(platform)
                )
                continue
            for rid in rids:
                absence = model.unavailable_for(self.records[rid], now)
                hours = int(absence.total_seconds() // 3600) if absence else 0
                items[f"unavailable:{rid}"] = texts["unavailable"].format(
                    name=self.name(rid), hours=hours
                )
        return items

    def _suspect_alerts(self) -> dict[str, str]:
        """Appareils « à surveiller » : une notification par cycle de pile."""
        texts = TEXTS[_lang(self.hass)]
        return {
            f"suspect:{rid}:{self.records[rid]['cycle']['start']}": texts["suspect"].format(
                name=self.name(rid)
            )
            for rid in self.active()
            if self.rate_info(rid)["suspect"]
        }

    def _integration_name(self, platform: str) -> str:
        for entry in self.hass.config_entries.async_entries(platform):
            return entry.title or platform
        return platform

    async def _async_notify(self) -> None:
        """Un seul message groupé, seulement pour ce qui est nouveau (anti-répétition)."""
        items = self.alerts()
        items.update(self._suspect_alerts())
        questions = {f"q:{q}:{rid}" for rid, q in self.questions()}
        current = set(items) | questions
        new = current - set(self.notified)
        if current != set(self.notified):
            self.notified = sorted(current)
            self._save()
        if not new or not self.admin_target:
            return
        lang = _lang(self.hass)
        lines = [items[key] for key in sorted(new) if key in items]
        if new & questions:
            lines.append(TEXTS[lang]["questions"].format(count=len(questions)))
        await async_notify_admin(
            self.hass,
            self.admin_target,
            TEXTS[lang]["title"],
            "\n".join(lines),
            {"tag": DOMAIN, "group": DOMAIN},
        )

    # -------------------------------------------------------------- résumés

    def summary(self) -> dict[str, Any]:
        """Chiffres des capteurs de synthèse."""
        now = dt_util.utcnow()
        low, down = [], []
        weakest: tuple[float, str] | None = None
        for rid in self.active():
            rec = self.records[rid]
            state = self.status(rid, now)
            if state == model.STATUS_LOW:
                low.append(self.name(rid))
            elif state == model.STATUS_UNAVAILABLE:
                down.append(self.name(rid))
            level = rec.get("last_level")
            if (
                rec["kind"] == model.KIND_LEVEL
                and level is not None
                and (weakest is None or level < weakest[0])
            ):
                weakest = (level, self.name(rid))
        return {
            "low": sorted(low),
            "unavailable": sorted(down),
            "questions": len(self.questions()),
            "weakest": weakest,
            "tracked": len(self.active()),
        }

    def battery_view(self, rid: str, now: datetime | None = None) -> dict[str, Any]:
        """Une pile telle que le panneau l'affiche."""
        now = now or dt_util.utcnow()
        rec = self.records[rid]
        absence = model.unavailable_for(rec, now)
        return {
            "id": rid,
            "entity_id": rec["entity_id"],
            "name": self.name(rid),
            "integration": self.platform(rid),
            "kind": rec["kind"],
            "level": rec.get("last_level"),
            "status": self.status(rid, now),
            "unavailable_hours": (
                None if absence is None else round(absence.total_seconds() / 3600, 1)
            ),
            "threshold": model.effective_threshold(rec, self.default_threshold),
            "threshold_own": rec.get("threshold"),
            "threshold_locked": model.threshold_locked(rec),
            "derogation": rec.get("derogation"),
            "proposal": rec.get("proposal"),
            "biased": rec.get("biased"),
            "excluded": self.excluded(rid),
            "excluded_auto": rec.get("excluded") is None and self.auto_excluded(rid),
            "questions": model.pending_questions(rec),
            "replaced": rec.get("question_replaced"),
            "first_seen": rec["first_seen"],
            "cycle": {
                "start": rec["cycle"]["start"],
                "partial": bool(rec["cycle"].get("partial")),
                "days": model.cycle_days(rec, now),
            },
            "cycles": list(rec.get("cycles") or []),
            "autonomy_months": rec.get("autonomy_months"),
            **self.rate_info(rid),
        }


def _fmt(value: float) -> str:
    return str(int(value)) if float(value).is_integer() else f"{value:.1f}"


ANSWERS = {
    QUESTION_NEW: (ANSWER_YES, ANSWER_NO),
    QUESTION_REPLACED: (ANSWER_YES, ANSWER_NO, ANSWER_KEEP, ANSWER_RANGE),
    QUESTION_DEROGATION: (ANSWER_CONFIRM, ANSWER_REFUSE),
}

__all__ = ["ANSWERS", "NAME", "BatteryBriefRuntime", "UnknownBattery"]
