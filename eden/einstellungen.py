"""Einstellungsdateien schreiben (Phase 10.3, Launcher).

`config.toml` (allgemein) und `config.local.toml` (Geheimes) sind TOML-Dateien. Python kann TOML nur
lesen; geschrieben wird hier ein einfaches TOML für das, was der Launcher braucht: Tabellen mit
Texten, Zahlen und Wahrheitswerten, auch verschachtelt ([anbieter.lokal]). Vorhandene Werte bleiben
erhalten, nur die geänderten werden ersetzt – Kommentare in der Datei gehen dabei verloren (deshalb
steht oben ein Hinweis).
"""

from __future__ import annotations

import json
import tomllib
from pathlib import Path
from typing import Any

KOPF = ("# Geschrieben vom Eden-Launcher (Startseite). Du kannst sie auch selbst bearbeiten;\n"
        "# alle Einstellungen mit Erklärung: config.example.toml\n\n")
LOESCHEN = object()  # als Wert: diesen Schlüssel entfernen


def lesen(pfad: Path) -> dict[str, Any]:
    if not pfad.is_file():
        return {}
    with pfad.open("rb") as fh:
        return tomllib.load(fh)


def zusammenfuehren(alt: dict[str, Any], neu: dict[str, Any]) -> dict[str, Any]:
    ergebnis = dict(alt)
    for k, v in neu.items():
        if v is LOESCHEN:
            ergebnis.pop(k, None)
        elif isinstance(v, dict) and isinstance(ergebnis.get(k), dict):
            ergebnis[k] = zusammenfuehren(ergebnis[k], v)
        else:
            ergebnis[k] = v
    return ergebnis


def _wert(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int | float):
        return repr(v)
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)  # TOML-Grundtext ist JSON-kompatibel
    if isinstance(v, list):
        return "[" + ", ".join(_wert(x) for x in v) + "]"
    raise TypeError(f"Kann {type(v).__name__} nicht als TOML schreiben")


def toml_text(daten: dict[str, Any]) -> str:
    zeilen: list[str] = []

    def tabelle(name: str, inhalt: dict[str, Any]) -> None:
        einfach = {k: v for k, v in inhalt.items() if not isinstance(v, dict)}
        unter = {k: v for k, v in inhalt.items() if isinstance(v, dict)}
        if name and (einfach or not unter):
            zeilen.append(f"[{name}]")
        for k, v in einfach.items():
            zeilen.append(f"{_schluessel(k)} = {_wert(v)}")
        if name and (einfach or not unter):
            zeilen.append("")
        for k, v in unter.items():
            tabelle(f"{name}.{_schluessel(k)}" if name else _schluessel(k), v)

    tabelle("", daten)
    return "\n".join(zeilen).rstrip() + "\n"


def _schluessel(k: str) -> str:
    return k if k.replace("_", "").replace("-", "").isalnum() and k.isascii() else json.dumps(k)


def aendern(pfad: Path, aenderungen: dict[str, Any]) -> dict[str, Any]:
    """Datei lesen, Änderungen einarbeiten, zurückschreiben. Liefert den neuen Inhalt."""
    inhalt = zusammenfuehren(lesen(pfad), aenderungen)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(KOPF + toml_text(inhalt), encoding="utf-8")
    return inhalt
