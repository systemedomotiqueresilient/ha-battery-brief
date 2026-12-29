"""Norme SDR : barème de qualité, manifest, modules copiés, traductions, panneau, versions."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
DOMAIN = "battery_brief"
INTEGRATION = ROOT / "custom_components" / DOMAIN

# Empreintes publiées dans ha-sdr pour les versions copiées.
IQS_CHECK_VERSION = "1.1.0"
IQS_CHECK_SHA256 = "f4039d561eb45567d8b57dc568438434aa3bf8f680ea65c1f4b83b4cdf904376"
ADMIN_PHONE_SHA256 = "38f74609b319ceb0c56395ff13454d8bbdc72246b1dc02bcf6ad4babf768ddf8"
CONTRIBUTING_SHA256 = "b3a2985ab532e930183309a9c44d96d2945c8149218f3cdb43f2f5da5c5cf394"

sys.path.insert(0, str(ROOT / "tools"))
import iqs_check  # noqa: E402


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_iqs_check_copied_unchanged() -> None:
    assert iqs_check.IQS_CHECK_VERSION == IQS_CHECK_VERSION
    assert _sha(ROOT / "tools" / "iqs_check.py") == IQS_CHECK_SHA256


def test_quality_scale_silver() -> None:
    """Aucun todo en bronze ni en argent, format du cœur, contrôles SDR."""
    errors = iqs_check.run(INTEGRATION, tier="silver")
    assert errors == [], "\n".join(errors)


def test_publication_rules() -> None:
    errors = iqs_check.check_publication(INTEGRATION)
    assert errors == [], "\n".join(errors)


def test_manifest_conforms() -> None:
    import check_manifest  # noqa: PLC0415

    manifest = INTEGRATION / "manifest.json"
    assert check_manifest.main(["check_manifest.py", str(manifest), str(ROOT / "VERSION")]) == 0


def test_shared_files_copied_unchanged() -> None:
    assert _sha(INTEGRATION / "admin_phone.py") == ADMIN_PHONE_SHA256
    assert _sha(ROOT / "CONTRIBUTING.md") == CONTRIBUTING_SHA256


def _keys(data: dict, prefix: str = "") -> set[str]:
    keys: set[str] = set()
    for key, value in data.items():
        path = f"{prefix}.{key}" if prefix else key
        keys |= _keys(value, path) if isinstance(value, dict) else {path}
    return keys


def test_translations_have_same_keys() -> None:
    en = json.loads((INTEGRATION / "translations/en.json").read_text(encoding="utf-8"))
    fr = json.loads((INTEGRATION / "translations/fr.json").read_text(encoding="utf-8"))
    assert _keys(en) == _keys(fr)
    assert not (INTEGRATION / "strings.json").exists()


def test_fixable_issues_have_no_description() -> None:
    """hassfest : une réparation avec fix_flow n'a pas de description propre (exclusion)."""
    for lang in ("en", "fr"):
        data = json.loads((INTEGRATION / f"translations/{lang}.json").read_text(encoding="utf-8"))
        for key, issue in data["issues"].items():
            assert not ("fix_flow" in issue and "description" in issue), f"{lang}: {key}"


def test_french_uses_tu() -> None:
    """Règle SDR du 2026-12-26 : le lecteur est tutoyé, jamais vouvoyé."""
    fr = (INTEGRATION / "translations/fr.json").read_text(encoding="utf-8")
    js = (INTEGRATION / "frontend/battery-brief-panel.js").read_text(encoding="utf-8")
    for text in (fr, js):
        assert not re.search(r"\b(vous|votre|vos)\b", text, re.IGNORECASE)


def test_panel_is_safe() -> None:
    """Leçons de la revue du catalogue : pas d'innerHTML, pas de rechargement automatique."""
    js = (INTEGRATION / "frontend/battery-brief-panel.js").read_text(encoding="utf-8")
    for forbidden in (
        "innerHTML",
        "outerHTML",
        "insertAdjacentHTML",
        "document.write",
        "location.reload",
        "sessionStorage",
        "PANEL_VERSION",
    ):
        assert forbidden not in js, forbidden


def test_versions_are_consistent() -> None:
    version = (ROOT / "VERSION").read_text().strip()
    manifest = json.loads((INTEGRATION / "manifest.json").read_text())
    const = (INTEGRATION / "const.py").read_text()
    pyproject = (ROOT / "pyproject.toml").read_text()
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert manifest["version"] == version
    assert f'VERSION: Final = "{version}"' in const
    assert f'version = "{version}"' in pyproject
    assert f"## [{version}]" in changelog
    hacs = json.loads((ROOT / "hacs.json").read_text())
    assert hacs["filename"] == f"{DOMAIN}.zip" and hacs["zip_release"] is True
