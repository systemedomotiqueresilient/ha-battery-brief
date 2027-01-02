"""Logique pure : seuils, relève biaisée, dérogation, cycles, vitesse de baisse."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from custom_components.battery_brief import model
from custom_components.battery_brief.const import (
    ANSWER_CONFIRM,
    ANSWER_KEEP,
    ANSWER_NO,
    ANSWER_RANGE,
    ANSWER_REFUSE,
    ANSWER_YES,
)

T0 = datetime(2026, 12, 1, 12, 0, tzinfo=datetime.now().astimezone().tzinfo)


def rec(level: float | None = 80.0) -> dict:
    r = model.new_record("sensor.door_battery", model.KIND_LEVEL, T0)
    if level is not None:
        model.on_level(r, level, T0, 15, 24)
    return r


def test_new_record_is_partial_until_answered() -> None:
    r = rec()
    assert r["question_new"] is True
    assert r["cycle"]["partial"] is True
    assert model.pending_questions(r) == ["new"]
    model.answer_new(r, True)
    assert r["cycle"]["partial"] is False
    assert model.pending_questions(r) == []
    r2 = rec()
    model.answer_new(r2, False)
    assert r2["cycle"]["partial"] is True


def test_low_with_hysteresis() -> None:
    r = rec(20)
    model.on_level(r, 15, T0, 15, 24)
    assert r["low_active"] is True
    assert model.status(r, T0, 24) == model.STATUS_LOW
    model.on_level(r, 17, T0, 15, 24)  # sous seuil + 5 : reste basse
    assert r["low_active"] is True
    model.on_level(r, 20, T0, 15, 24)
    assert r["low_active"] is False


def test_threshold_range_and_lock() -> None:
    r = rec()
    model.set_threshold(r, 25)
    assert model.effective_threshold(r, 15) == 25
    model.set_threshold(r, None)
    assert model.effective_threshold(r, 15) == 15
    with pytest.raises(model.ThresholdOutOfRange):
        model.set_threshold(r, 31)
    with pytest.raises(model.ThresholdOutOfRange):
        model.set_threshold(r, 9)
    r["derogation"] = {"threshold": 45, "confirmed": model.iso(T0)}
    assert model.effective_threshold(r, 15) == 45
    with pytest.raises(model.ThresholdLocked):
        model.set_threshold(r, 20)


def test_rise_asks_if_replaced_and_closes_cycle() -> None:
    r = rec(40)
    model.answer_new(r, True)
    later = T0 + timedelta(days=100)
    events = model.on_level(r, 100, later, 15, 24)
    assert events == ["replaced"]
    assert model.pending_questions(r) == ["replaced"]
    model.answer_replaced(r, ANSWER_YES, later)
    assert r["cycles"][-1]["days"] == 100.0
    assert r["cycles"][-1]["end_level"] == 40
    assert r["cycles"][-1]["partial"] is False
    assert r["cycle"]["start"] == model.iso(later)
    assert r["samples"] == [[model.dt_util.as_local(later).date().isoformat(), 100]]


def test_answer_replaced_no_and_invalid() -> None:
    r = rec(40)
    model.on_level(r, 100, T0, 15, 24)
    model.answer_replaced(r, ANSWER_NO, T0)
    assert r["question_replaced"] is None and r["cycles"] == []
    with pytest.raises(ValueError):
        model.answer_replaced(r, "maybe", T0)
    model.answer_replaced(r, ANSWER_YES, T0)  # plus de question : rien
    assert r["cycles"] == []


def test_short_outage_is_not_a_biased_reading() -> None:
    """Pile changée en avance (absence courte) : remplacement, pas de biais."""
    r = rec(20)
    model.on_unavailable(r, T0)
    events = model.on_level(r, 100, T0 + timedelta(minutes=5), 15, 24)
    assert events == ["replaced"]
    assert r["biased"] is None
    assert r["unavailable_since"] is None


def test_outage_without_rise_is_communication_only() -> None:
    r = rec(60)
    model.on_unavailable(r, T0)
    model.on_unavailable(r, T0 + timedelta(hours=1))  # garde la première date
    assert r["unavailable_since"] == model.iso(T0)
    assert model.status(r, T0 + timedelta(hours=30), 24) == model.STATUS_UNAVAILABLE
    assert model.on_level(r, 59, T0 + timedelta(hours=30), 15, 24) == []
    assert r["biased"] is None


def test_biased_reading_learns_threshold_in_range() -> None:
    r = rec(22)
    model.on_unavailable(r, T0)
    events = model.on_level(r, 100, T0 + timedelta(days=3), 15, 24)
    assert events == ["replaced", "biased", "learned"]
    assert r["biased"]["extinction"] == 22
    assert r["threshold"] == 27  # 22 + marge de 5
    assert r["proposal"] is None


def test_biased_reading_already_covered() -> None:
    r = rec(22)
    model.set_threshold(r, 30)
    model.on_level(r, 24, T0, 15, 24)
    model.on_unavailable(r, T0)
    # 24 sous le seuil de 30 : l'alerte avait bien sonné, pas de biais
    assert model.on_level(r, 100, T0 + timedelta(days=3), 15, 24) == ["replaced"]
    r2 = rec(23)
    model.set_threshold(r2, 30)
    model.on_level(r2, 31, T0, 15, 24)
    model.on_unavailable(r2, T0)
    # 31 + 5 = 36 > 30 : dérogation proposée
    assert "proposal" in model.on_level(r2, 100, T0 + timedelta(days=3), 15, 24)


def test_biased_reading_proposes_derogation_above_range() -> None:
    r = rec(40)
    model.on_unavailable(r, T0)
    events = model.on_level(r, 100, T0 + timedelta(days=2), 15, 24)
    assert events == ["replaced", "biased", "proposal"]
    assert r["proposal"]["threshold"] == 45
    assert set(model.pending_questions(r)) == {"replaced", "derogation", "new"}
    model.answer_derogation(r, ANSWER_CONFIRM, T0)
    assert model.threshold_locked(r)
    assert model.effective_threshold(r, 15) == 45
    with pytest.raises(ValueError):
        model.answer_derogation(r, "maybe", T0)
    model.answer_derogation(r, ANSWER_REFUSE, T0)  # plus de proposition : rien
    assert model.threshold_locked(r)


def test_refused_derogation_goes_to_top_of_range() -> None:
    r = rec(40)
    model.on_unavailable(r, T0)
    model.on_level(r, 100, T0 + timedelta(days=2), 15, 24)
    model.answer_derogation(r, ANSWER_REFUSE, T0)
    assert not model.threshold_locked(r)
    assert model.effective_threshold(r, 15) == 30


def test_derogation_after_replacement_keep_or_range() -> None:
    r = rec(80)
    r["derogation"] = {"threshold": 45, "confirmed": model.iso(T0)}
    model.on_level(r, 50, T0, 15, 24)
    model.on_level(r, 100, T0 + timedelta(days=50), 15, 24)
    model.answer_replaced(r, ANSWER_KEEP, T0 + timedelta(days=50))
    assert model.threshold_locked(r)
    model.on_level(r, 60, T0 + timedelta(days=80), 15, 24)
    model.on_level(r, 100, T0 + timedelta(days=90), 15, 24)
    model.answer_replaced(r, ANSWER_RANGE, T0 + timedelta(days=90))
    assert not model.threshold_locked(r)
    assert model.effective_threshold(r, 15) == 30


def test_new_extinction_level_while_derogated() -> None:
    """Nouvelle extinction due à la pile, au-dessus du seuil dérogé : nouvelle proposition."""
    r = rec(80)
    r["derogation"] = {"threshold": 45, "confirmed": model.iso(T0)}
    model.on_level(r, 50, T0, 15, 24)
    model.on_unavailable(r, T0)
    events = model.on_level(r, 100, T0 + timedelta(days=2), 15, 24)
    assert events == ["replaced", "biased", "proposal"]
    assert r["proposal"]["threshold"] == 55
    # Extinction sous le seuil dérogé : l'alerte avait sonné, pas de biais
    r2 = rec(80)
    r2["derogation"] = {"threshold": 45, "confirmed": model.iso(T0)}
    model.on_unavailable(r2, T0)
    r2["level_before"] = 40
    assert model.on_level(r2, 100, T0 + timedelta(days=2), 15, 24) == ["replaced"]


def test_learned_threshold_in_range_while_derogated_changes_nothing() -> None:
    r = rec(80)
    r["derogation"] = {"threshold": 12, "confirmed": model.iso(T0)}
    model.on_unavailable(r, T0)
    r["level_before"] = 20  # 20 + 5 = 25, dans la plage : seuil grisé, rien ne change
    assert model.on_level(r, 100, T0 + timedelta(days=2), 15, 24) == ["replaced", "biased"]
    assert r["threshold"] is None


def test_learned_never_lowers_the_threshold() -> None:
    r = rec(80)
    r["threshold"] = 12
    model.on_unavailable(r, T0)
    r["level_before"] = 13  # 13 + 5 = 18 > 12 : seuil relevé
    assert model.on_level(r, 100, T0 + timedelta(days=2), 15, 24) == [
        "replaced",
        "biased",
        "learned",
    ]
    assert r["threshold"] == 18
    r2 = rec(80)
    r2["threshold"] = 29
    model.on_unavailable(r2, T0)
    r2["level_before"] = 29.5  # 34,5 → 35 > 30 : dérogation proposée
    assert "proposal" in model.on_level(r2, 100, T0 + timedelta(days=2), 15, 24)
    r3 = rec(80)
    r3["threshold"] = 25
    model.on_unavailable(r3, T0)
    r3["level_before"] = 18  # sous le seuil de 25 : pas de biais
    assert model.on_level(r3, 100, T0 + timedelta(days=2), 15, 24) == ["replaced"]


def test_binary_battery() -> None:
    r = model.new_record("binary_sensor.door_battery", model.KIND_BINARY, T0)
    assert model.on_binary(r, True, T0) == []
    assert model.status(r, T0, 24) == model.STATUS_LOW
    assert model.on_binary(r, False, T0) == ["replaced"]
    assert r["question_replaced"]["from"] is None


def test_drain_rate_and_suspicion() -> None:
    r = rec(100)
    model.answer_new(r, True)
    assert model.drain_rate(r) is None
    for day in range(1, 11):
        model.on_level(r, 100 - 2 * day, T0 + timedelta(days=day), 15, 24)
    model.on_level(r, 80, T0 + timedelta(days=10, hours=1), 15, 24)  # même jour : remplace
    assert len(r["samples"]) == 11
    rate = model.drain_rate(r)
    assert rate == pytest.approx(2.0)
    assert model.days_left(r, rate, 15) == 32
    assert model.suspicion(r, rate, []) is None
    r["autonomy_months"] = 24  # 2 ans : 0,137 % par jour attendus
    assert model.expected_rate(r) == pytest.approx(100 / (24 * 30.44))
    assert model.suspicion(r, rate, []) == "maker"
    r["autonomy_months"] = None
    assert model.suspicion(r, rate, [0.1, 0.2]) == "peers"
    assert model.suspicion(r, rate, [1.0]) is None
    r["cycle"]["partial"] = True  # premier cycle partiel : jamais jugé
    assert model.suspicion(r, rate, [0.1]) is None
    assert model.days_left(r, None, 15) is None


def test_drain_rate_needs_days_and_drop() -> None:
    r = rec(100)
    model.on_level(r, 99, T0 + timedelta(days=10), 15, 24)
    assert model.drain_rate(r) is None  # baisse de 1 point seulement
    r2 = rec(100)
    model.on_level(r2, 85, T0 + timedelta(days=3), 15, 24)
    assert model.drain_rate(r2) is None  # 3 jours seulement (et moins de 20 points)
    model.on_level(r2, 80, T0 + timedelta(days=3, hours=1), 15, 24)
    assert model.drain_rate(r2) is not None  # 20 points : baisse rapide (0.1.4)


def test_status_unknown_and_unavailable_for() -> None:
    r = model.new_record("sensor.x", model.KIND_LEVEL, T0)
    assert model.status(r, T0, 24) == model.STATUS_UNKNOWN
    assert model.unavailable_for(r, T0) is None
    assert model.cycle_days(r, T0 + timedelta(days=2)) == 2.0
    assert model.parse(None) is None
    model.answer_replaced(r, ANSWER_YES, T0)  # aucune question : rien
    assert r["cycles"] == []


def test_fast_drop_real_case_snzb04() -> None:
    """Essai de terrain : SNZB-04 défectueux, 100 % → 11,5 % en 19 h (cycle complet)."""
    r = rec(100)
    model.answer_new(r, True)
    model.on_level(r, 60, T0 + timedelta(hours=6), 15, 24)
    # Avant 12 h : pas encore de vitesse, même avec 40 points perdus.
    assert model.fast_drop(r) is None
    assert model.drain_rate(r) is None
    model.on_level(r, 11.5, T0 + timedelta(hours=19), 15, 24)
    assert model.fast_drop(r) == (88.5, 19.0)
    rate = model.drain_rate(r)
    assert rate == pytest.approx(88.5 / (19 / 24))
    # Sans autonomie annoncée ni appareil identique : « baisse rapide ».
    assert model.suspicion(r, rate, []) == "fast"


def test_fast_drop_needs_twenty_points() -> None:
    r = rec(100)
    model.answer_new(r, True)
    model.on_level(r, 81, T0 + timedelta(hours=20), 15, 24)
    assert model.fast_drop(r) is None
    assert model.drain_rate(r) is None


def test_end_of_life_cliff_is_not_fast() -> None:
    """Chute normale d'une pile bouton après des mois : moyenne lente, rien à signaler."""
    r = rec(100)
    model.answer_new(r, True)
    model.on_level(r, 90, T0 + timedelta(days=290), 15, 24)
    model.on_level(r, 5, T0 + timedelta(days=300), 15, 24)
    rate = model.drain_rate(r)
    assert rate == pytest.approx(95 / 300)
    assert model.suspicion(r, rate, []) is None


def test_fast_drop_on_partial_cycle_is_shown_not_judged() -> None:
    r = rec(100)  # pile pas forcément neuve
    model.on_level(r, 50, T0 + timedelta(hours=24), 15, 24)
    rate = model.drain_rate(r)
    assert rate == pytest.approx(50.0)
    assert model.suspicion(r, rate, []) is None


def test_cycle_started_before_first_mark_uses_next_reading() -> None:
    """Cycle commencé avant la 0.1.4 : le repère est la première mesure reçue ensuite."""
    r = rec(None)
    model.answer_new(r, True)
    assert "first_level" not in r["cycle"]
    model.on_level(r, 70, T0 + timedelta(days=3), 15, 24)
    assert r["cycle"]["first_level"] == 70
    model.on_level(r, 45, T0 + timedelta(days=3, hours=13), 15, 24)
    assert model.fast_drop(r) == (25.0, 13.0)


def test_replaced_battery_starts_new_mark() -> None:
    r = rec(30)
    model.answer_new(r, True)
    model.on_level(r, 100, T0 + timedelta(days=40), 15, 24)
    model.answer_replaced(r, ANSWER_YES, T0 + timedelta(days=40, hours=1))
    assert r["cycle"]["first_level"] == 100
    assert r["cycle"]["first_at"] == model.iso(T0 + timedelta(days=40))
    model.on_level(r, 70, T0 + timedelta(days=41), 15, 24)
    assert model.fast_drop(r) == (30.0, 24.0)
    assert model.suspicion(r, model.drain_rate(r), []) == "fast"
