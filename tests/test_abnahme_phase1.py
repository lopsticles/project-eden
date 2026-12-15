"""Abnahme Phase 1: Die Welt tickt ein Jahr ohne Fehler und ist wieder ladbar.

Ein durchgehender Jahreslauf muss exakt dem Lauf entsprechen, der mehrfach an zufälligen
Stellen angehalten, gespeichert, neu geladen und fortgesetzt wird – Zustand und Protokoll.
"""

import random
import sqlite3
from contextlib import closing
from pathlib import Path

from eden.config import DEFAULTS
from eden.simulation import kalender
from eden.simulation.erschaffung import neue_welt
from eden.simulation.schleife import Simulation
from eden.speicher import laden, speichern

JAHR = kalender.ticks_pro_jahr(DEFAULTS["welt"]["ticks_pro_tag"])


def inhalt(pfad: Path) -> list[str]:
    """Kompletter Datenbankinhalt als SQL-Text, zum exakten Vergleich zweier Welten."""
    with closing(sqlite3.connect(pfad)) as db:
        return list(db.iterdump())


def test_jahr_mit_unterbrechungen_gleich_jahr_am_stueck(tmp_path: Path):
    am_stueck = tmp_path / "am_stueck.db"
    Simulation(neue_welt(DEFAULTS["welt"])).laufen(JAHR, am_stueck)

    unterbrochen = tmp_path / "unterbrochen.db"
    speichern(neue_welt(DEFAULTS["welt"]), unterbrochen)
    zufall = random.Random("abnahme")
    unterbrechungen = 0
    while (welt := laden(unterbrochen)).tick < JAHR:
        rest = JAHR - welt.tick
        # Mitten in einem Tag anhalten (nicht nur an Tagesgrenzen), wie bei Strg+C.
        stopp_nach = zufall.randint(1, min(rest, 2000))
        zaehler = iter(range(rest + 1))
        def anhalten(z=zaehler, grenze=stopp_nach) -> bool:
            return next(z) >= grenze

        Simulation(welt).laufen(rest, unterbrochen, anhalten=anhalten)
        unterbrechungen += 1

    assert unterbrechungen >= 5
    assert laden(unterbrochen).tick == JAHR
    assert inhalt(unterbrochen) == inhalt(am_stueck)


def test_jahr_laeuft_vollstaendig(tmp_path: Path):
    pfad = tmp_path / "welt.db"
    sim = Simulation(neue_welt(DEFAULTS["welt"]))
    assert sim.laufen(JAHR, pfad) == JAHR
    welt = laden(pfad)
    zeit = kalender.zeitpunkt(welt.tick, welt.ticks_pro_tag)
    assert (zeit.jahr, zeit.tag_im_jahr, zeit.stunde) == (2, 1, 0)
    assert all(b.lebendig for b in welt.bewohner.values())
    assert all(0 <= b.x <= welt.breite and 0 <= b.y <= welt.hoehe for b in welt.bewohner.values())
