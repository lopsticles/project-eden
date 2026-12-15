"""Preise der Modelle (US-Dollar je Token), aus der öffentlichen OpenRouter-Liste.

Die Liste wird höchstens einmal am Tag geholt und neben der Welt zwischengespeichert.
Lokale Modelle (Ollama usw.) kosten nichts.
"""

from __future__ import annotations

import json
import threading
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from eden import __version__

OPENROUTER_MODELLE = "https://openrouter.ai/api/v1/models"
GUELTIG_SEKUNDEN = 24 * 3600


@dataclass(frozen=True)
class Preis:
    ein: float  # $ je Eingabe-Token
    aus: float  # $ je Ausgabe-Token

    def kosten(self, tokens_ein: int, tokens_aus: int) -> float:
        return tokens_ein * self.ein + tokens_aus * self.aus


KOSTENLOS = Preis(0.0, 0.0)


class Preisliste:
    def __init__(self, zwischenspeicher: Path | None = None) -> None:
        self.zwischenspeicher = zwischenspeicher
        self._preise: dict[str, Preis] | None = None
        self._lock = threading.Lock()  # nur ein Download, auch bei vielen gleichzeitigen Anfragen

    def _laden(self) -> dict[str, Preis]:
        roh = None
        if self.zwischenspeicher and self.zwischenspeicher.is_file() and \
                time.time() - self.zwischenspeicher.stat().st_mtime < GUELTIG_SEKUNDEN:
            roh = json.loads(self.zwischenspeicher.read_text())
        if roh is None:
            auftrag = urllib.request.Request(
                OPENROUTER_MODELLE, headers={"User-Agent": f"project-eden/{__version__}"})
            with urllib.request.urlopen(auftrag, timeout=30) as antwort:
                roh = json.loads(antwort.read())
            if self.zwischenspeicher:
                self.zwischenspeicher.parent.mkdir(parents=True, exist_ok=True)
                self.zwischenspeicher.write_text(json.dumps(roh))
        preise = {}
        for m in roh.get("data", []):
            p = m.get("pricing") or {}
            try:
                preise[m["id"]] = Preis(float(p.get("prompt", 0)), float(p.get("completion", 0)))
            except (TypeError, ValueError):
                continue
        return preise

    def openrouter(self, modell: str) -> Preis | None:
        """Preis eines OpenRouter-Modells, oder None, wenn unbekannt/nicht erreichbar."""
        with self._lock:
            if self._preise is None:
                try:
                    self._preise = self._laden()
                except (OSError, ValueError):
                    return None
        return self._preise.get(modell)
