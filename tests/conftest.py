"""Garde commune à tous les tests."""

from __future__ import annotations

# --- Aucun accès disque sur la boucle principale (leçon de la revue du catalogue, 2026-12-18) ---
# Chaque test échoue si le code de l'intégration (hors socle copié hub_sdr) appelle stat, lstat,
# listdir, scandir, access ou open depuis la boucle d'événements. Un appel direct fait par un
# test (fonction synchrone appelée telle quelle) n'est pas compté.
import asyncio as _asyncio
import builtins as _builtins
import os as _os
import sys as _sys

import pytest

_LOOP_IO_NAMES = ("stat", "lstat", "listdir", "scandir", "access")


def _loop_io_caller() -> str | None:
    try:
        _asyncio.get_running_loop()
    except RuntimeError:
        return None
    frame = _sys._getframe(2)
    while frame:
        name = frame.f_code.co_filename
        if "/coverage/" in name:
            return None  # outil de mesure de couverture, pas le code de l'intégration
        if "custom_components" in name and "/tests/" not in name and "hub_sdr" not in name:
            caller = frame
            while (
                caller
                and "custom_components" in caller.f_code.co_filename
                and "/tests/" not in caller.f_code.co_filename
            ):
                caller = caller.f_back
            if caller and "/tests/" in caller.f_code.co_filename:
                return None  # appel direct d'un test
            return f"{name.split('custom_components/')[1]}:{frame.f_lineno} {frame.f_code.co_name}"
        frame = frame.f_back
    return None


@pytest.fixture(autouse=True)
def no_disk_access_in_event_loop(monkeypatch: pytest.MonkeyPatch):
    hits: list[str] = []

    def wrap(name, func):
        def wrapper(*args, **kwargs):
            if (where := _loop_io_caller()) is not None:
                hits.append(f"{name} : {where}")
            return func(*args, **kwargs)

        return wrapper

    for name in _LOOP_IO_NAMES:
        monkeypatch.setattr(_os, name, wrap(name, getattr(_os, name)))
    monkeypatch.setattr(_builtins, "open", wrap("open", _builtins.open))
    yield
    assert not hits, "Accès disque sur la boucle d'événements : " + ", ".join(sorted(set(hits)))


# --- Fixtures de Battery Brief ---
from collections.abc import Callable  # noqa: E402
from typing import Any  # noqa: E402

from homeassistant.core import HomeAssistant, ServiceCall  # noqa: E402
from homeassistant.helpers import device_registry as dr, entity_registry as er  # noqa: E402
from pytest_homeassistant_custom_component.common import MockConfigEntry  # noqa: E402

from custom_components.battery_brief.const import (  # noqa: E402
    CONF_DEFAULT_THRESHOLD,
    CONF_UNAVAILABLE_HOURS,
    DOMAIN,
)

pytest_plugins = "pytest_homeassistant_custom_component"

TARGET = "notify.mobile_app_phone"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Autorise le chargement de custom_components/ pendant les tests."""


@pytest.fixture
async def ha_deps(hass: HomeAssistant) -> None:
    """Dépendances (http, frontend…) déclarées chargées sans les démarrer."""
    hass.config.components.update({"frontend", "http", "repairs", "websocket_api"})


@pytest.fixture
def notifications(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Service notify.mobile_app_phone factice : garde les messages envoyés."""
    sent: list[dict[str, Any]] = []

    async def _handle(call: ServiceCall) -> None:
        sent.append(dict(call.data))

    hass.services.async_register("notify", "mobile_app_phone", _handle)
    return sent


def make_entry(**kwargs: Any) -> MockConfigEntry:
    params: dict[str, Any] = {
        "domain": DOMAIN,
        "title": "Battery Brief",
        "data": {"admin_notify_target": TARGET},
        "options": {CONF_DEFAULT_THRESHOLD: 15, CONF_UNAVAILABLE_HOURS: 24},
        "version": 1,
        "minor_version": 1,
    }
    params.update(kwargs)
    return MockConfigEntry(**params)


@pytest.fixture
def add_battery(hass: HomeAssistant) -> Callable[..., str]:
    """Crée un appareil d'une autre intégration avec son entité pile."""
    zha = MockConfigEntry(domain="zha", title="Zigbee")
    zha.add_to_hass(hass)

    def _add(
        name: str,
        level: str | None = "80",
        *,
        domain: str = "sensor",
        platform: str = "zha",
        model: str = "Door sensor",
        model_id: str | None = None,
        manufacturer: str = "Acme",
        unit: str | None = "%",
        device_class: str = "battery",
    ) -> str:
        device = dr.async_get(hass).async_get_or_create(
            config_entry_id=zha.entry_id,
            identifiers={(platform, name)},
            name=name,
            manufacturer=manufacturer,
            model=model,
            model_id=model_id,
        )
        entity = er.async_get(hass).async_get_or_create(
            domain,
            platform,
            f"{name}_battery",
            suggested_object_id=f"{name}_battery",
            device_id=device.id,
            original_device_class=device_class,
            unit_of_measurement=unit,
            config_entry=zha,
        )
        if level is not None:
            attrs = {"device_class": device_class}
            if unit:
                attrs["unit_of_measurement"] = unit
            hass.states.async_set(entity.entity_id, level, attrs)
        return entity.entity_id

    return _add


async def setup_entry(hass: HomeAssistant, entry: MockConfigEntry | None = None) -> MockConfigEntry:
    entry = entry or make_entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


@pytest.fixture(autouse=True)
def no_frontend_files():
    """Le JavaScript n'est pas servi pendant les tests (pas de serveur http)."""
    from unittest.mock import AsyncMock, patch  # noqa: PLC0415

    # Le socle hub_sdr sert aussi ses fichiers quand hass.http existe : dans les tests
    # WebSocket, le serveur de test est déjà démarré (routeur figé), d'où une erreur
    # selon l'ordre des tâches. Les fichiers statiques ne sont pas testés ici.
    with (
        patch("custom_components.battery_brief._async_register_frontend", new=AsyncMock()),
        patch(
            "custom_components.battery_brief.hub_sdr._async_serve_static",
            new=AsyncMock(),
        ),
    ):
        yield
