"""Logique de Battery Brief, sans Home Assistant : une fiche par pile suivie.

Une fiche est un dictionnaire JSON (gardé tel quel dans .storage). Les fonctions
de ce module la lisent et la modifient ; elles ne touchent ni au disque ni au
réseau, ce qui les rend faciles à tester.

Vocabulaire :
- niveau : pourcentage remonté par l'appareil (capteur de classe battery) ;
- seuil : niveau en dessous duquel la pile est « basse » ;
- relève biaisée : l'appareil s'est éteint alors qu'il annonçait encore de la
  charge ; on le sait quand il revient, après une longue absence, avec une pile
  bien plus chargée ;
- dérogation : seuil au-dessus de la plage normale, confirmé par l'administrateur ;
- cycle : vie d'une pile, de sa mise en place à son remplacement.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
import math
from statistics import median
from typing import Any

from homeassistant.util import dt as dt_util

from .const import (
    ANSWER_CONFIRM,
    ANSWER_KEEP,
    ANSWER_NO,
    ANSWER_RANGE,
    ANSWER_REFUSE,
    ANSWER_YES,
    DAYS_PER_MONTH,
    DEROGATION_MAX,
    FAST_MIN_DROP,
    FAST_MIN_HOURS,
    FAST_RATE,
    HYSTERESIS,
    LEARNED_MARGIN,
    MAX_CYCLES,
    MAX_SAMPLES,
    RATE_MIN_DAYS,
    RATE_MIN_DROP,
    RETURN_THRESHOLD,
    RISE_POINTS,
    SUSPECT_FACTOR,
    THRESHOLD_MAX,
    THRESHOLD_MIN,
)

KIND_LEVEL = "level"
KIND_BINARY = "binary"

STATUS_OK = "ok"
STATUS_LOW = "low"
STATUS_UNAVAILABLE = "unavailable"
STATUS_UNKNOWN = "unknown"


class ThresholdLocked(ValueError):
    """Le seuil est grisé pendant une dérogation."""


class ThresholdOutOfRange(ValueError):
    """Le seuil doit rester dans la plage 10–30 %."""


def iso(moment: datetime) -> str:
    return moment.isoformat()


def parse(value: str | None) -> datetime | None:
    return dt_util.parse_datetime(value) if value else None


def new_record(entity_id: str, kind: str, now: datetime, ask_new: bool = True) -> dict[str, Any]:
    """Fiche d'une pile découverte : la découverte vaut mise en service."""
    return {
        "entity_id": entity_id,
        "kind": kind,
        "first_seen": iso(now),
        "excluded": None,  # None : choix automatique (rechargeables exclus)
        "threshold": None,  # None : seuil par défaut de l'intégration
        "derogation": None,
        "proposal": None,
        "biased": None,
        "question_new": ask_new,
        "question_replaced": None,
        # Tant que l'administrateur n'a pas dit « pile neuve », le cycle est partiel.
        "cycle": {"start": iso(now), "partial": True},
        "cycles": [],
        "samples": [],
        "last_level": None,
        "last_seen": None,
        "unavailable_since": None,
        "level_before": None,
        "low_active": False,
        "autonomy_months": None,
    }


def threshold_locked(rec: dict[str, Any]) -> bool:
    return rec.get("derogation") is not None


def effective_threshold(rec: dict[str, Any], default: int) -> int:
    if derogation := rec.get("derogation"):
        return int(derogation["threshold"])
    value = rec.get("threshold")
    return int(value) if value is not None else int(default)


def set_threshold(rec: dict[str, Any], value: int | None) -> None:
    """Seuil propre à l'appareil, dans la plage ; None revient au seuil par défaut."""
    if threshold_locked(rec):
        raise ThresholdLocked
    if value is not None and not THRESHOLD_MIN <= int(value) <= THRESHOLD_MAX:
        raise ThresholdOutOfRange
    rec["threshold"] = None if value is None else int(value)


def _update_low(rec: dict[str, Any], level: float, default: int) -> None:
    threshold = effective_threshold(rec, default)
    if level <= threshold:
        rec["low_active"] = True
    elif level >= threshold + HYSTERESIS:
        rec["low_active"] = False


def recheck_low(rec: dict[str, Any], default: int) -> None:
    """Réévalue « pile basse » après un changement de seuil, sans nouvelle mesure."""
    if rec["kind"] == KIND_LEVEL and rec.get("last_level") is not None:
        _update_low(rec, float(rec["last_level"]), default)


def add_sample(rec: dict[str, Any], level: float, now: datetime) -> None:
    """Un point par jour local (le dernier du jour), pour la vitesse de baisse."""
    day = dt_util.as_local(now).date().isoformat()
    samples: list[list[Any]] = rec["samples"]
    if samples and samples[-1][0] == day:
        samples[-1][1] = level
    else:
        samples.append([day, level])
    del samples[:-MAX_SAMPLES]


def on_unavailable(rec: dict[str, Any], now: datetime) -> None:
    """L'appareil ne répond plus : on retient le dernier niveau connu."""
    if rec.get("unavailable_since") is None:
        rec["unavailable_since"] = iso(now)
        rec["level_before"] = rec.get("last_level")


def unavailable_for(rec: dict[str, Any], now: datetime) -> timedelta | None:
    since = parse(rec.get("unavailable_since"))
    return None if since is None else now - since


def on_level(
    rec: dict[str, Any], level: float, now: datetime, default: int, hours: int
) -> list[str]:
    """Nouveau niveau remonté. Renvoie les événements détectés.

    - "replaced" : le niveau est remonté d'au moins RISE_POINTS points ; on
      demandera à l'administrateur si la pile a été changée ;
    - "biased" : l'appareil revient après une indisponibilité avérée (au moins
      `hours` heures) avec une pile bien plus chargée, alors qu'il n'était pas
      sous son seuil avant de s'éteindre : la relève était fausse ;
    - "learned" : le seuil de l'appareil a été relevé dans la plage, d'après le
      niveau d'extinction appris ;
    - "proposal" : le niveau d'extinction appris dépasse la plage ; une
      dérogation est proposée à l'administrateur.
    """
    events: list[str] = []
    threshold = effective_threshold(rec, default)
    previous = rec.get("last_level")
    absence = unavailable_for(rec, now)
    if absence is not None:
        before = rec.get("level_before")
        if before is not None and level >= before + RISE_POINTS:
            events.append("replaced")
            rec["question_replaced"] = {"from": before, "to": level, "at": iso(now)}
            if absence >= timedelta(hours=hours) and before > threshold:
                events.extend(_learn_extinction(rec, before, now))
        rec["unavailable_since"] = None
        rec["level_before"] = None
    elif previous is not None and level >= previous + RISE_POINTS:
        events.append("replaced")
        rec["question_replaced"] = {"from": previous, "to": level, "at": iso(now)}

    rec["last_level"] = level
    rec["last_seen"] = iso(now)
    add_sample(rec, level, now)
    cycle = rec["cycle"]
    if cycle.get("first_level") is None:
        # Premier repère du cycle (y compris un cycle commencé avant la 0.1.4).
        cycle["first_level"] = level
        cycle["first_at"] = iso(now)
    if "replaced" in events:
        # La nouvelle pile ne doit pas rester « basse » en attendant la réponse.
        rec["low_active"] = False
    _update_low(rec, level, default)
    return events


def _learn_extinction(rec: dict[str, Any], extinction: float, now: datetime) -> list[str]:
    rec["biased"] = {"extinction": extinction, "at": iso(now)}
    learned = math.ceil(extinction + LEARNED_MARGIN)
    if learned <= THRESHOLD_MAX:
        if threshold_locked(rec):
            return ["biased"]
        # L'extinction est au-dessus du seuil actuel : le seuil appris est donc
        # toujours plus haut, jamais plus bas.
        rec["threshold"] = learned
        return ["biased", "learned"]
    proposed = min(learned, DEROGATION_MAX)
    rec["proposal"] = {"threshold": proposed, "extinction": extinction, "at": iso(now)}
    return ["biased", "proposal"]


def on_binary(rec: dict[str, Any], low: bool, now: datetime) -> list[str]:
    """Capteur binaire de pile (bas / normal). Pas de niveau, donc ni biais ni durée."""
    events: list[str] = []
    rec["unavailable_since"] = None
    rec["level_before"] = None
    if rec.get("low_active") and not low:
        events.append("replaced")
        rec["question_replaced"] = {"from": None, "to": None, "at": iso(now)}
    rec["low_active"] = low
    rec["last_seen"] = iso(now)
    return events


def _close_cycle(rec: dict[str, Any], end: datetime, end_level: float | None) -> None:
    cycle = rec["cycle"]
    start = parse(cycle["start"]) or end
    rec["cycles"].append(
        {
            "start": cycle["start"],
            "end": iso(end),
            "days": round((end - start).total_seconds() / 86400, 1),
            "partial": bool(cycle.get("partial")),
            "end_level": end_level,
        }
    )
    del rec["cycles"][:-MAX_CYCLES]


def answer_new(rec: dict[str, Any], is_new: bool) -> None:
    """« Pile neuve ? » à la découverte : oui = cycle complet, sinon cycle partiel."""
    rec["question_new"] = False
    rec["cycle"]["partial"] = not is_new


def answer_replaced(rec: dict[str, Any], answer: str, now: datetime) -> None:
    """« Pile remplacée ? ». Avec une dérogation : garder le seuil ou revenir à 30 %."""
    if answer not in (ANSWER_YES, ANSWER_NO, ANSWER_KEEP, ANSWER_RANGE):
        raise ValueError(answer)
    question = rec.get("question_replaced")
    rec["question_replaced"] = None
    if answer == ANSWER_NO or question is None:
        return
    at = parse(question.get("at")) or now
    _close_cycle(rec, at, question.get("from"))
    rec["cycle"] = {"start": iso(at), "partial": False}
    if question.get("to") is not None:
        rec["cycle"]["first_level"] = question["to"]
        rec["cycle"]["first_at"] = iso(at)
    rec["question_new"] = False
    rec["low_active"] = False
    rec["samples"] = []
    if rec.get("last_level") is not None:
        add_sample(rec, rec["last_level"], at)
    if rec.get("derogation") and answer == ANSWER_RANGE:
        # Retour dans la plage : 30 %, le haut de la plage (l'appareil a déjà
        # montré une relève biaisée). Le réglage n'est plus grisé.
        rec["derogation"] = None
        rec["threshold"] = RETURN_THRESHOLD


def answer_derogation(rec: dict[str, Any], answer: str, now: datetime) -> None:
    """Dérogation proposée : confirmée, le seuil est grisé ; refusée, il passe à 30 %."""
    if answer not in (ANSWER_CONFIRM, ANSWER_REFUSE):
        raise ValueError(answer)
    proposal = rec.get("proposal")
    rec["proposal"] = None
    if proposal is None:
        return
    if answer == ANSWER_CONFIRM:
        rec["derogation"] = {"threshold": int(proposal["threshold"]), "confirmed": iso(now)}
    else:
        rec["derogation"] = None
        rec["threshold"] = RETURN_THRESHOLD


def pending_questions(rec: dict[str, Any]) -> list[str]:
    questions = []
    if rec.get("question_new"):
        questions.append("new")
    if rec.get("question_replaced"):
        questions.append("replaced")
    if rec.get("proposal"):
        questions.append("derogation")
    return questions


def fast_drop(rec: dict[str, Any]) -> tuple[float, float] | None:
    """(points perdus, heures) depuis la première mesure du cycle, si la baisse est massive.

    Moyenne depuis le début du cycle : la chute normale d'une pile en fin de vie,
    après des mois, ne donne pas une baisse rapide.
    """
    cycle = rec.get("cycle") or {}
    first_level, first_at = cycle.get("first_level"), parse(cycle.get("first_at"))
    last_level, last_seen = rec.get("last_level"), parse(rec.get("last_seen"))
    if None in (first_level, first_at, last_level, last_seen):
        return None
    hours = (last_seen - first_at).total_seconds() / 3600
    drop = float(first_level) - float(last_level)
    if hours < FAST_MIN_HOURS or drop < FAST_MIN_DROP:
        return None
    return drop, hours


def drain_rate(rec: dict[str, Any]) -> float | None:
    """Baisse moyenne en % par jour sur le cycle en cours, ou None si trop tôt."""
    samples = rec.get("samples") or []
    if len(samples) < 2:
        return _fast_rate(rec)
    first_day, first_level = date.fromisoformat(samples[0][0]), float(samples[0][1])
    last_day, last_level = date.fromisoformat(samples[-1][0]), float(samples[-1][1])
    days = (last_day - first_day).days
    drop = first_level - last_level
    if days < RATE_MIN_DAYS or drop < RATE_MIN_DROP:
        return _fast_rate(rec)
    return drop / days


def _fast_rate(rec: dict[str, Any]) -> float | None:
    fast = fast_drop(rec)
    return None if fast is None else fast[0] / (fast[1] / 24)


def expected_rate(rec: dict[str, Any]) -> float | None:
    """Baisse attendue d'après l'autonomie annoncée par le fabricant (facultative)."""
    months = rec.get("autonomy_months")
    if not months:
        return None
    return 100.0 / (float(months) * DAYS_PER_MONTH)


def suspicion(rec: dict[str, Any], rate: float | None, peer_rates: list[float]) -> str | None:
    """Pourquoi l'appareil est suspect ("fast", "maker" ou "peers"), ou None.

    Un premier cycle partiel (pile pas forcément neuve) n'est jamais jugé.
    """
    if rate is None or rec["cycle"].get("partial"):
        return None
    if rate >= FAST_RATE:
        return "fast"
    expected = expected_rate(rec)
    if expected and rate > SUSPECT_FACTOR * expected:
        return "maker"
    if peer_rates and rate > SUSPECT_FACTOR * median(peer_rates):
        return "peers"
    return None


def days_left(rec: dict[str, Any], rate: float | None, default: int) -> int | None:
    level = rec.get("last_level")
    if rate is None or level is None or rate <= 0:
        return None
    return max(0, int((level - effective_threshold(rec, default)) / rate))


def cycle_days(rec: dict[str, Any], now: datetime) -> float:
    start = parse(rec["cycle"]["start"]) or now
    return round((now - start).total_seconds() / 86400, 1)


def status(rec: dict[str, Any], now: datetime, hours: int) -> str:
    absence = unavailable_for(rec, now)
    if absence is not None and absence >= timedelta(hours=hours):
        return STATUS_UNAVAILABLE
    if rec.get("low_active"):
        return STATUS_LOW
    if rec.get("last_seen") is None:
        return STATUS_UNKNOWN
    return STATUS_OK
