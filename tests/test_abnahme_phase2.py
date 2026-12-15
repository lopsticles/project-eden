"""Abnahme Phase 2: Das Dorf überlebt ohne KI; eine Dürre führt spürbar zu Hunger.

Geprüft über mehrere Welten (Startwerte), jeweils derselbe Verlauf mit und ohne Dürre.
"""

import pytest

from eden.config import DEFAULTS
from eden.simulation import eingriffe, kalender
from eden.simulation.erschaffung import STARTVORRAT, neue_welt
from eden.simulation.schleife import Simulation

TAG = 24
JAHR = kalender.TAGE_PRO_JAHR * TAG
SOMMER = kalender.TAGE_PRO_JAHRESZEIT * TAG
STARTWERTE = (11, 4711, 31337)


def nahrung(w) -> float:
    return next(o for o in w.orte.values() if o.art == "lager").vorrat["nahrung"]


def lebende(w):
    return [b for b in w.bewohner.values() if b.lebendig]


@pytest.mark.parametrize("startwert", STARTWERTE)
def test_ohne_eingriff_zwei_stabile_jahre(startwert):
    sim = Simulation(neue_welt({**DEFAULTS["welt"], "startwert": startwert}))
    for jahr in (1, 2):
        sim.laufen(JAHR)
        w = sim.welt
        assert len(lebende(w)) >= 19, f"Jahr {jahr}: zu viele Tote"  # höchstens ein Unglück
        assert all(b.beduerfnisse["gesundheit"] > 50 for b in lebende(w))
        assert nahrung(w) > STARTVORRAT["nahrung"] * 0.75, f"Jahr {jahr}: Lager schrumpft"
    tode = [e.daten["ursache"] for e in sim.welt.neue_ereignisse if e.art == "tod"]
    assert "verhungert" not in tode and "verdurstet" not in tode


@pytest.mark.parametrize("startwert", STARTWERTE)
def test_duerre_fuehrt_zu_hunger(startwert):
    def verlauf(mit_duerre: bool):
        sim = Simulation(neue_welt({**DEFAULTS["welt"], "startwert": startwert}))
        sim.laufen(SOMMER)  # Frühling normal
        if mit_duerre:
            eingriffe.duerre(sim.welt, tage=kalender.TAGE_PRO_JAHRESZEIT, staerke=0.7)
        sim.laufen(SOMMER + 30 * TAG)  # Sommer + Ernte im Herbst
        nach_ernte = nahrung(sim.welt)
        sim.laufen(JAHR - sim.welt.tick)  # bis Jahresende
        return nach_ernte, sim.welt

    normal_ernte, normal = verlauf(mit_duerre=False)
    duerre_ernte, duerre = verlauf(mit_duerre=True)

    # Die Ernte fällt deutlich kleiner aus …
    assert duerre_ernte < normal_ernte * 0.5
    # … und im Winter wird gehungert: Lager leer, Tote durch Hunger.
    assert nahrung(duerre) < 1
    verhungert = [b for b in duerre.bewohner.values() if b.todesursache == "verhungert"]
    assert len(verhungert) >= 5
    assert all(b.lebendig for b in normal.bewohner.values() if b.todesursache != "unfall")
