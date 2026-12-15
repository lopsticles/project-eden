"""Datenmodell der Welt: reine Datenklassen ohne Logik und ohne Speicherzugriff."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from eden.simulation.karte import Ort

# Bedürfnisse laufen von 0 (schlecht) bis 100 (voll erfüllt).
BEDUERFNISSE = ("saettigung", "durst", "energie", "gesundheit")
# Persönlichkeitszüge laufen von 0.0 bis 1.0.
ZUEGE = ("offenheit", "vertraeglichkeit", "fleiss", "risikofreude")


@dataclass
class Bewohner:
    id: int
    name: str
    geschlecht: str  # "w" oder "m"
    geburtstick: int  # negativ = vor Simulationsbeginn geboren
    x: float
    y: float
    beduerfnisse: dict[str, float]
    persoenlichkeit: dict[str, float]
    eltern: tuple[int, ...] = ()
    lebendig: bool = True
    modell: str | None = None  # z. B. "lokal:qwen" – ab Phase 4
    taetigkeit: str = "frei"  # frei, unterwegs, trinken, essen, schlafen
    ziel: int | None = None  # ID des Ortes, zu dem der Bewohner gerade geht
    konstitution: float = 1.0  # körperliche Robustheit 0.8–1.2: Mangel und Krankheit wirken /k
    krankheit: float = 0.0  # Schwere 0 (gesund) bis 100
    letzter_unfall: int | None = None  # Tick
    todestick: int | None = None
    todesursache: str | None = None
    # Tagesplan der KI (siehe denken.py), z. B. {"tag": 12, "arbeit": "holzen", "essen": "sparsam",
    # "treffen": "Alrik", "gedanke": "…", "ziel": "…"}; leer = Regeln
    plan: dict[str, Any] = field(default_factory=dict)
    # Meinung über andere, Schlüssel = ID als Text: {"17": {"zuneigung": 0.2, "vertrauen": -0.1,
    # "notiz": "…", "gespraeche": 3}} – Werte von -1 bis 1, siehe gespraeche.py
    beziehungen: dict[str, dict[str, Any]] = field(default_factory=dict)
    # Eigene Habe (Phase 6.2), z. B. {"nahrung": 3.0, "holz": 10.0} – das Lager gehört allen
    habe: dict[str, float] = field(default_factory=dict)
    # Gewählter Schlafplatz (Phase 7.3): ID einer Hütte oder eines Hauses, None = Lagerfeuer
    schlafplatz: int | None = None
    # Familie (Phase 8), z. B. {"partner": [17]} – siehe familie.py
    familie: dict[str, Any] = field(default_factory=dict)
    # Fertigkeiten (Phase 8.5), z. B. {"feld": 0.5, "holz": 0.3, …} – leer = Welt von vor 8.5, siehe fertigkeiten.py
    fertigkeiten: dict[str, float] = field(default_factory=dict)
    # Arbeitsgedächtnis (die letzten Erinnerungen); vollständig in der Datenbank, siehe gedaechtnis.py
    gedaechtnis: list[Erinnerung] = field(default_factory=list)


@dataclass
class Ereignis:
    tick: int
    art: str  # z. B. "welt_erschaffen", "geburt", "handel"
    text: str
    beteiligte: tuple[int, ...] = ()
    daten: dict[str, Any] = field(default_factory=dict)
    id: int | None = None  # wird beim Speichern vergeben


@dataclass
class Erinnerung:
    tick: int
    art: str  # wie die Ereignisart, später auch „gespraech“, „rueckblick“
    text: str
    wichtigkeit: int  # 1 (belanglos) bis 10 (prägend)
    beteiligte: tuple[int, ...] = ()
    id: int | None = field(default=None, compare=False)  # wird beim Speichern vergeben


@dataclass
class Welt:
    name: str
    startwert: int
    ticks_pro_tag: int
    breite: int
    hoehe: int
    tick: int = 0
    lebensjahre: int = 1  # Lebensjahre je Simulationsjahr (Phase 8.1)
    karte: list[str] = field(default_factory=list)  # eine Zeichenkette pro Zeile, siehe karte.py
    lage: dict[str, Any] = field(default_factory=dict)  # andauernde Lagen, z. B. {"duerre": {…}}
    orte: dict[int, Ort] = field(default_factory=dict)
    bewohner: dict[int, Bewohner] = field(default_factory=dict)
    # Dorfregeln (Phase 6.3): [{"id": 1, "text": "…", "von": 6, "tick": 120, "aufgehoben": None}, …]
    regeln: list[dict[str, Any]] = field(default_factory=list)
    # Versammlungen, angekündigte und laufende (siehe versammlung.py); beendete bleiben kurz stehen
    versammlungen: list[dict[str, Any]] = field(default_factory=list)
    # Was die Welt sonst festhält (nach der Testwoche, Dez. 2026), z. B. {"behalten_ab": Tick, ab dem
    # die KI im Rückblick selbst wählt, was sie behält (rueckblick.py); "lagerbuch": […] (lagerbuch.py)}
    aufzeichnungen: dict[str, Any] = field(default_factory=dict)
    # Neue, noch nicht gespeicherte Ereignisse. Das vollständige Protokoll liegt nur in der
    # Datenbank, damit die Welt im Speicher klein bleibt, egal wie lange sie läuft.
    neue_ereignisse: list[Ereignis] = field(default_factory=list)
    # Tägliche Messwerte, die noch nicht gespeichert sind (siehe messwerte.py).
    neue_messwerte: list[dict[str, float]] = field(default_factory=list)
    # Neue, noch nicht gespeicherte Erinnerungen: (Bewohner-ID, Erinnerung)
    neue_erinnerungen: list[tuple[int, Erinnerung]] = field(default_factory=list)
    standardmodell: str = field(default="regeln", compare=False, repr=False)  # aus der Laufzeit
    # Wer gerade redet: Bewohner-ID → Tick, bis zu dem er beim Gespräch bleibt (nur zur Laufzeit)
    im_gespraech: dict[int, int] = field(default_factory=dict, compare=False)
    # Was gerade gesagt wird: Bewohner-ID → {"mit": ID, "text": …} (nur zur Anzeige, nur zur Laufzeit)
    reden: dict[int, dict[str, Any]] = field(default_factory=dict, compare=False)
    # Wer von neuen Ereignissen erfahren will (z. B. Anlässe für KI-Bewohner), nur zur Laufzeit
    zuhoerer: list[Any] = field(default_factory=list, compare=False, repr=False)

    def melde(self, art: str, text: str, beteiligte: tuple[int, ...] = (), **daten: Any) -> None:
        """Ein Ereignis zum aktuellen Tick festhalten – und wer beteiligt ist, erinnert sich."""
        from eden.simulation.gedaechtnis import aus_ereignis  # spät: vermeidet Kreisimport

        ereignis = Ereignis(self.tick, art, text, tuple(beteiligte), daten)
        self.neue_ereignisse.append(ereignis)
        aus_ereignis(self, ereignis)
        for hoerer in self.zuhoerer:
            hoerer(self, ereignis)

    def naechste_bewohner_id(self) -> int:
        return max(self.bewohner, default=0) + 1
