"""Einstellungen laden.

Reihenfolge: eingebaute Standardwerte < config.toml < config.local.toml.
config.local.toml ist für private Werte (API-Schlüssel) und wird von Git ignoriert.
"""

from __future__ import annotations

import tomllib
from copy import deepcopy
from pathlib import Path
from typing import Any

DEFAULTS: dict[str, Any] = {
    "welt": {
        "name": "Eden",
        "startwert": 4711,
        "bewohner": 20,
        "ticks_pro_tag": 24,
        # Lebensjahre je Simulationsjahr (Phase 8.1): alle altern gleich schneller, Jahreszeiten bleiben.
        # Gilt beim Erschaffen und wird mit der Welt gespeichert.
        "lebensjahre_pro_jahr": 4,
    },
    "speicher": {
        "datenbank": "data/eden.db",
    },
    "ki": {
        # Modell für Bewohner ohne eigene Zuweisung: "regeln" (keine KI), "test" (Test-Modell),
        # "openrouter:qwen/qwen3.7-flash", "lokal:qwen3:8b" …
        "standard": "regeln",
        # Rückfallmodell (Phase 10.1): antwortet, wenn das Modell besetzt, nicht erreichbar oder am
        # Limit ist – z. B. "openrouter:qwen/qwen3.7-flash" hinter einem lokalen Modell. "" = keins
        # (dann leben die Betroffenen für diese Entscheidung nach Regeln).
        "rueckfall": "",
        "budget_usd": 5.0,  # je Welt; danach handeln die Bewohner nach Regeln
        "budget_monat_usd": None,  # Dauerbetrieb: höchstens so viel je Kalendermonat (UTC); None = kein Limit
        "max_parallel": 20,  # so viele Anfragen gleichzeitig (alle Morgenpläne in einer Runde)
        "zeitlimit_s": 60,
        "warten_s": 5.0,  # so lange wartet die Welt morgens höchstens auf Pläne
        "gespraeche_pro_tag": 1,  # je Bewohner
        "anlaesse_pro_tag": 2,  # je Bewohner: so oft darf er tagsüber auf ein Ereignis reagieren
        "gesellschaft": True,  # False = Kontrolllauf ohne Phase 6 (Anlässe, Habe, Austausch, Versammlungen)
        # Eine Richtung für alle Bewohner ("" = keine). Bis Dez. 2026: „Überlebe und entwickle dich –
        # und finde den Sinn deines Lebens.“ – seitdem leer: Was jemand will, ergibt sich aus seiner Lage.
        "leitsatz": "",
    },
    "anbieter": {
        "openrouter": {"art": "openrouter"},  # Schlüssel in config.local.toml
        "lokal": {"art": "ollama"},
    },
}

CONFIG_FILES = ("config.toml", "config.local.toml")


def _merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _merge(result[key], value)
        else:
            result[key] = value
    return result


def load_config(directory: Path | str = ".") -> dict[str, Any]:
    """Standardwerte mit den Einstellungsdateien im Verzeichnis zusammenführen."""
    config = deepcopy(DEFAULTS)
    for name in CONFIG_FILES:
        path = Path(directory) / name
        if path.is_file():
            with path.open("rb") as fh:
                config = _merge(config, tomllib.load(fh))
    return config
