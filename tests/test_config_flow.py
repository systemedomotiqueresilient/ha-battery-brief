"""Config flow et options flow."""

from __future__ import annotations

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.battery_brief.const import DOMAIN

from .conftest import setup_entry


async def test_user_flow(hass: HomeAssistant, ha_deps, notifications) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"admin_notify_target": "phone", "default_threshold": 20, "unavailable_hours": 24},
    )
    assert result["errors"] == {"admin_notify_target": "invalid_target"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "admin_notify_target": "notify.mobile_app_phone",
            "default_threshold": 20,
            "unavailable_hours": 48,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["description"] == "where_to_find"  # dernier écran : où trouver la page
    assert result["data"] == {"admin_notify_target": "notify.mobile_app_phone"}
    assert result["options"] == {"default_threshold": 20, "unavailable_hours": 48}
    await hass.async_block_till_done()

    again = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert again["type"] is FlowResultType.ABORT
    assert again["reason"] == "single_instance_allowed"


async def test_options_flow(hass: HomeAssistant, ha_deps) -> None:
    entry = await setup_entry(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"admin_notify_target": "bad", "default_threshold": 25, "unavailable_hours": 12},
    )
    assert result["errors"] == {"admin_notify_target": "invalid_target"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"default_threshold": 25, "unavailable_hours": 12}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.data["admin_notify_target"] is None
    assert entry.options == {"default_threshold": 25, "unavailable_hours": 12}
    assert entry.runtime_data.default_threshold == 25
