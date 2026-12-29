"""Config flow et options flow de Battery Brief."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)
import voluptuous as vol

from .admin_phone import (
    CONF_ADMIN_NOTIFY_TARGET,
    is_valid_target,
    normalize_target,
    suggest_admin_target,
)
from .const import (
    CONF_DEFAULT_THRESHOLD,
    CONF_UNAVAILABLE_HOURS,
    DEFAULT_THRESHOLD,
    DEFAULT_UNAVAILABLE_HOURS,
    DOMAIN,
    NAME,
    THRESHOLD_MAX,
    THRESHOLD_MIN,
    UNAVAILABLE_HOURS_MAX,
    UNAVAILABLE_HOURS_MIN,
)


def _target_field(hass: HomeAssistant, current: str | None) -> dict[Any, Any]:
    """Champ « téléphone admin » prérempli selon la convention commune."""
    default, choices = suggest_admin_target(hass, current)
    key = vol.Optional(
        CONF_ADMIN_NOTIFY_TARGET,
        description={"suggested_value": default} if default else None,
    )
    return {
        key: SelectSelector(
            SelectSelectorConfig(
                options=choices,
                custom_value=True,
                mode=SelectSelectorMode.DROPDOWN,
                sort=False,
            )
        )
    }


def _settings_fields(threshold: int, hours: int) -> dict[Any, Any]:
    return {
        vol.Required(CONF_DEFAULT_THRESHOLD, default=threshold): NumberSelector(
            NumberSelectorConfig(
                min=THRESHOLD_MIN,
                max=THRESHOLD_MAX,
                step=1,
                mode=NumberSelectorMode.SLIDER,
                unit_of_measurement="%",
            )
        ),
        vol.Required(CONF_UNAVAILABLE_HOURS, default=hours): NumberSelector(
            NumberSelectorConfig(
                min=UNAVAILABLE_HOURS_MIN,
                max=UNAVAILABLE_HOURS_MAX,
                step=1,
                mode=NumberSelectorMode.BOX,
                unit_of_measurement="h",
            )
        ),
    }


def _check_target(user_input: dict[str, Any], errors: dict[str, str]) -> str | None:
    """Valide la cible saisie ; un champ vide signifie « non définie »."""
    raw = (user_input.get(CONF_ADMIN_NOTIFY_TARGET) or "").strip()
    if raw and not is_valid_target(raw):
        errors[CONF_ADMIN_NOTIFY_TARGET] = "invalid_target"
    return normalize_target(raw)


def _settings(user_input: dict[str, Any]) -> dict[str, int]:
    return {
        CONF_DEFAULT_THRESHOLD: int(user_input[CONF_DEFAULT_THRESHOLD]),
        CONF_UNAVAILABLE_HOURS: int(user_input[CONF_UNAVAILABLE_HOURS]),
    }


class BatteryBriefConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ajout de l'intégration depuis l'interface."""

    VERSION = 1
    MINOR_VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            target = _check_target(user_input, errors)
            if not errors:
                # Dernier écran : où retrouver la page (menu de gauche, ou Hub SDR).
                return self.async_create_entry(
                    title=NAME,
                    data={CONF_ADMIN_NOTIFY_TARGET: target},
                    options=_settings(user_input),
                    description="where_to_find",
                )
        schema = vol.Schema(
            {
                **_target_field(self.hass, None),
                **_settings_fields(DEFAULT_THRESHOLD, DEFAULT_UNAVAILABLE_HOURS),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return BatteryBriefOptionsFlow()


class BatteryBriefOptionsFlow(OptionsFlow):
    """Téléphone admin (écrit dans entry.data), seuil par défaut et délai (options)."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self.config_entry
        errors: dict[str, str] = {}
        if user_input is not None:
            target = _check_target(user_input, errors)
            if not errors:
                # Source unique de vérité pour la cible : entry.data
                self.hass.config_entries.async_update_entry(
                    entry, data={**entry.data, CONF_ADMIN_NOTIFY_TARGET: target}
                )
                return self.async_create_entry(data=_settings(user_input))
        options = entry.options
        schema = vol.Schema(
            {
                **_target_field(self.hass, entry.data.get(CONF_ADMIN_NOTIFY_TARGET)),
                **_settings_fields(
                    int(options.get(CONF_DEFAULT_THRESHOLD, DEFAULT_THRESHOLD)),
                    int(options.get(CONF_UNAVAILABLE_HOURS, DEFAULT_UNAVAILABLE_HOURS)),
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
