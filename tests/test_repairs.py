"""Réparations : questions à l'administrateur et regroupement du Hub SDR."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.components.repairs import ConfirmRepairFlow
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import issue_registry as ir

from custom_components.battery_brief.const import DOMAIN
from custom_components.battery_brief.repairs import (
    NewBatteriesFlow,
    QuestionFlow,
    async_create_fix_flow,
)

from .conftest import setup_entry


def _bind(flow, hass: HomeAssistant, issue_id: str):
    flow.hass = hass
    flow.handler = DOMAIN
    flow.issue_id = issue_id
    return flow


async def test_new_batteries_flow(hass: HomeAssistant, ha_deps, add_battery) -> None:
    door = add_battery("door", "80")
    window = add_battery("window", "80")
    entry = await setup_entry(hass)
    runtime = entry.runtime_data
    rid_door = runtime._rid_for(door)

    flow = await async_create_fix_flow(hass, "new_batteries", None)
    assert isinstance(flow, NewBatteriesFlow)
    _bind(flow, hass, "new_batteries")
    result = await flow.async_step_init()
    assert result["type"] is FlowResultType.FORM
    assert result["description_placeholders"] == {"count": "2"}
    result = await flow.async_step_init({"new": [rid_door]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert runtime.records[rid_door]["cycle"]["partial"] is False
    assert runtime.records[runtime._rid_for(window)]["cycle"]["partial"] is True
    assert ir.async_get(hass).async_get_issue(DOMAIN, "new_batteries") is None

    again = _bind(await async_create_fix_flow(hass, "new_batteries", None), hass, "new_batteries")
    assert (await again.async_step_init())["type"] is FlowResultType.ABORT


async def test_replaced_and_derogation_flows(
    hass: HomeAssistant, ha_deps, add_battery, freezer
) -> None:
    door = add_battery("door", "40")
    entry = await setup_entry(hass)
    runtime = entry.runtime_data
    rid = runtime._rid_for(door)
    await runtime.async_answer_new([rid])
    hass.states.async_set(door, "unavailable")
    await hass.async_block_till_done()
    freezer.tick(timedelta(hours=30))
    hass.states.async_set(door, "100", {"device_class": "battery"})
    await hass.async_block_till_done()

    issue_id = f"threshold_derogation_{rid}"
    flow = _bind(await async_create_fix_flow(hass, issue_id, {"id": rid}), hass, issue_id)
    assert isinstance(flow, QuestionFlow)
    form = await flow.async_step_init()
    assert form["description_placeholders"] == {
        "name": "door",
        "extinction": "40%",
        "threshold": "45%",
    }
    assert (await flow.async_step_init({"answer": "confirm"}))[
        "type"
    ] is FlowResultType.CREATE_ENTRY
    assert runtime.records[rid]["derogation"]["threshold"] == 45

    issue_id = f"battery_replaced_{rid}"
    flow = _bind(await async_create_fix_flow(hass, issue_id, {"id": rid}), hass, issue_id)
    form = await flow.async_step_init()
    options = form["data_schema"].schema["answer"].config["options"]
    assert options == ["keep", "range", "no"]  # dérogation en place
    await flow.async_step_init({"answer": "range"})
    assert runtime.records[rid]["derogation"] is None
    assert runtime.records[rid]["threshold"] == 30

    # Question déjà répondue (dans le panneau, par exemple)
    flow = _bind(await async_create_fix_flow(hass, issue_id, {"id": rid}), hass, issue_id)
    assert (await flow.async_step_init())["type"] is FlowResultType.ABORT

    # Remplacement simple : oui / non
    hass.states.async_set(door, "50", {"device_class": "battery"})
    await hass.async_block_till_done()
    hass.states.async_set(door, "100", {"device_class": "battery"})
    await hass.async_block_till_done()
    flow = _bind(await async_create_fix_flow(hass, issue_id, {"id": rid}), hass, issue_id)
    form = await flow.async_step_init()
    assert form["data_schema"].schema["answer"].config["options"] == ["yes", "no"]


async def test_other_flows(hass: HomeAssistant, ha_deps) -> None:
    assert isinstance(await async_create_fix_flow(hass, "other", None), ConfirmRepairFlow)
    assert isinstance(
        await async_create_fix_flow(hass, "battery_replaced_x", None), ConfirmRepairFlow
    )
    flow = _bind(QuestionFlow("missing", "replaced"), hass, "battery_replaced_missing")
    assert (await flow.async_step_init())["type"] is FlowResultType.ABORT
    flow = _bind(NewBatteriesFlow(), hass, "new_batteries")
    assert (await flow.async_step_init())["type"] is FlowResultType.ABORT
