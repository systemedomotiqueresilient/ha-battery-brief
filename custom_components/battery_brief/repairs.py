"""Réparations de Battery Brief : les questions posées à l'administrateur.

- « Pile neuve ? » pour les piles découvertes (une seule réparation, groupée) ;
- « Pile remplacée ? » quand le niveau d'un appareil remonte ;
- « Dérogation au seuil ? » quand un appareil s'éteint au-dessus de 30 %.

La même question est aussi posée dans le panneau ; une réponse donnée d'un
côté fait disparaître la question de l'autre. Le regroupement du Hub SDR est
délégué au socle commun.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.repairs import ConfirmRepairFlow, RepairsFlow
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)
import voluptuous as vol

from . import hub_sdr
from .const import (
    ANSWER_CONFIRM,
    ANSWER_KEEP,
    ANSWER_NO,
    ANSWER_RANGE,
    ANSWER_REFUSE,
    ANSWER_YES,
    DOMAIN,
    ISSUE_DEROGATION,
    ISSUE_NEW_BATTERIES,
    ISSUE_REPLACED,
    QUESTION_DEROGATION,
    QUESTION_REPLACED,
)
from .runtime import BatteryBriefRuntime


def _runtime(hass: HomeAssistant) -> BatteryBriefRuntime | None:
    entries: list[ConfigEntry] = hass.config_entries.async_loaded_entries(DOMAIN)
    return entries[0].runtime_data if entries else None


class NewBatteriesFlow(RepairsFlow):
    """Coche les piles neuves ; les autres gardent un premier cycle partiel."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        runtime = _runtime(self.hass)
        pending = (
            [rid for rid, q in runtime.questions() if q == "new"] if runtime is not None else []
        )
        if not pending:
            return self.async_abort(reason="already_answered")
        if user_input is not None:
            await runtime.async_answer_new(list(user_input.get("new") or []))
            return self.async_create_entry(data={})
        options = [SelectOptionDict(value=rid, label=runtime.name(rid)) for rid in pending]
        schema = vol.Schema(
            {
                vol.Optional("new", default=[]): SelectSelector(
                    SelectSelectorConfig(
                        options=options, multiple=True, mode=SelectSelectorMode.LIST
                    )
                )
            }
        )
        return self.async_show_form(
            step_id="init",
            data_schema=schema,
            description_placeholders={"count": str(len(pending))},
        )


class QuestionFlow(RepairsFlow):
    """Pile remplacée ou dérogation : une liste de réponses, puis c'est appliqué."""

    def __init__(self, rid: str, question: str) -> None:
        self._rid = rid
        self._question = question

    def _answers(self, runtime: BatteryBriefRuntime) -> list[str]:
        if self._question == QUESTION_DEROGATION:
            return [ANSWER_CONFIRM, ANSWER_REFUSE]
        if runtime.records[self._rid].get("derogation"):
            return [ANSWER_KEEP, ANSWER_RANGE, ANSWER_NO]
        return [ANSWER_YES, ANSWER_NO]

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        runtime = _runtime(self.hass)
        if (
            runtime is None
            or self._rid not in runtime.records
            or self._question not in _pending(runtime, self._rid)
        ):
            return self.async_abort(reason="already_answered")
        answers = self._answers(runtime)
        if user_input is not None:
            await runtime.async_answer(self._rid, self._question, user_input["answer"])
            return self.async_create_entry(data={})
        schema = vol.Schema(
            {
                vol.Required("answer", default=answers[0]): SelectSelector(
                    SelectSelectorConfig(
                        options=answers,
                        mode=SelectSelectorMode.LIST,
                        translation_key=f"{self._question}_answer",
                    )
                )
            }
        )
        return self.async_show_form(
            step_id="init",
            data_schema=schema,
            description_placeholders=runtime.question_placeholders(self._rid, self._question)[1],
        )


def _pending(runtime: BatteryBriefRuntime, rid: str) -> list[str]:
    return [q for r, q in runtime.questions() if r == rid]


async def async_create_fix_flow(
    hass: HomeAssistant, issue_id: str, data: dict[str, Any] | None
) -> RepairsFlow:
    flow = await hub_sdr.async_create_fix_flow(hass, issue_id, data)
    if flow is not None:
        return flow
    rid = str((data or {}).get("id") or "")
    if issue_id == ISSUE_NEW_BATTERIES:
        return NewBatteriesFlow()
    if issue_id.startswith(f"{ISSUE_REPLACED}_") and rid:
        return QuestionFlow(rid, QUESTION_REPLACED)
    if issue_id.startswith(f"{ISSUE_DEROGATION}_") and rid:
        return QuestionFlow(rid, QUESTION_DEROGATION)
    return ConfirmRepairFlow()
