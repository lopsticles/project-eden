import random
from pathlib import Path

import pytest

from eden.config import DEFAULTS
from eden.simulation import beduerfnisse, gesundheit, handeln
from eden.simulation.erschaffung import neue_welt
from eden.simulation.modell import Bewohner
from eden.simulation.schleife import Simulation
from eden.speicher import laden

TAG = 24


def welt(tag: int = 0):
    w = neue_welt(DEFAULTS["welt"])
    w.tick = tag * TAG
    return w


def lager(w):
    return next(o for o in w.orte.values() if o.art == "lager")


class ImmerTreffer(random.Random):
    """Zufall, der immer 0 würfelt: alles, was passieren kann, passiert."""

    def random(self) -> float:
        return 0.0


def test_tod_bei_gesundheit_null():
    w = welt(10)
    b = w.bewohner[1]
    b.beduerfnisse.update(gesundheit=0.0, saettigung=0.0)
    gesundheit.system_gesundheit(w, random.Random(1))
    assert not b.lebendig and b.todesursache == "verhungert" and b.todestick == w.tick
    assert b.taetigkeit == "tot"
    assert any(e.art == "tod" and "verhungert" in e.text for e in w.neue_ereignisse)


def test_durst_ist_als_ursache_vorrangig():
    w = welt(10)
    b = w.bewohner[1]
    b.beduerfnisse.update(gesundheit=0.0, saettigung=0.0, durst=0.0)
    gesundheit.system_gesundheit(w, random.Random(1))
    assert b.todesursache == "verdurstet"


def test_tote_handeln_nicht_mehr(tmp_path: Path):
    w = welt(10)
    b = w.bewohner[1]
    b.beduerfnisse.update(gesundheit=0.0, durst=0.0)
    sim = Simulation(w)
    sim.laufen(3 * TAG, tmp_path / "w.db")
    tot = laden(tmp_path / "w.db").bewohner[1]
    assert not tot.lebendig and tot.todesursache and (tot.x, tot.y) == (b.x, b.y)
    assert tot.beduerfnisse == b.beduerfnisse  # nichts verändert sich mehr


def test_hungersnot_dauert_etwa_vier_wochen():
    """Winter, leeres Lager: Alle verhungern – aber erst nach rund vier Wochen."""
    w = welt(270)
    lager(w).vorrat["nahrung"] = 0.0
    sim = Simulation(w)
    sim.laufen(21 * TAG)
    # nach drei Wochen leben noch fast alle (ein Unfall oder eine Krankheit ist möglich)
    assert sum(b.lebendig for b in w.bewohner.values()) >= 18
    sim.laufen(20 * TAG)
    assert not any(b.lebendig for b in w.bewohner.values())
    ursachen = [b.todesursache for b in w.bewohner.values()]
    assert ursachen.count("verhungert") >= 15
    todestage = {b.todestick // TAG for b in w.bewohner.values() if b.todesursache == "verhungert"}
    assert len(todestage) >= 4  # unterschiedlich robust: nicht alle am selben Tag


def test_verdursten_dauert_etwa_fuenf_tage():
    b = Bewohner(1, "Berta", "w", 0, 1.0, 1.0,
                 {"saettigung": 100.0, "durst": 100.0, "energie": 100.0, "gesundheit": 100.0}, {})
    stunden = 0
    while b.beduerfnisse["gesundheit"] > 0:
        b.beduerfnisse["saettigung"] = 100.0
        beduerfnisse.aktualisiere(b, 1, im_schlaf=stunden % 24 >= 14)
        stunden += 1
    assert 4 * 24 < stunden < 6 * 24


# --- Krankheit -----------------------------------------------------------------------------


def test_krankheit_bricht_aus_und_heilt_bei_versorgung():
    w = welt(10)
    b = w.bewohner[1]
    gesundheit.system_gesundheit(w, ImmerTreffer())  # Tagesbeginn: alle erkranken
    assert b.krankheit == gesundheit.KRANKHEIT_START[0]
    w.tick += 1
    for _ in range(48):
        b.beduerfnisse.update(saettigung=90.0, durst=90.0)
        gesundheit.system_gesundheit(w, random.Random(0))
        w.tick += 1
        if b.krankheit == 0:
            break
    assert b.krankheit == 0 and b.lebendig
    assert any("wieder gesund" in e.text for e in w.neue_ereignisse)


def test_krankheit_verschlimmert_sich_bei_hunger():
    w = welt(10)
    w.tick += 1
    b = w.bewohner[1]
    b.krankheit = 40.0
    b.beduerfnisse.update(saettigung=10.0)
    gesundheit.system_gesundheit(w, random.Random(0))
    assert b.krankheit > 40.0


def test_kranke_ruhen_am_lagerfeuer():
    b = Bewohner(1, "Berta", "w", 0, 1.0, 1.0,
                 {"saettigung": 90.0, "durst": 90.0, "energie": 90.0, "gesundheit": 80.0}, {},
                 krankheit=50.0)
    assert handeln.entscheide(b, nacht=False, essen_da=True) == ("ruhen", "schlafplatz")
    b.beduerfnisse["durst"] = 10.0  # trinken geht vor
    assert handeln.entscheide(b, nacht=False, essen_da=True)[0] == "trinken"


def test_kranke_und_geschwaechte_leisten_weniger():
    b = Bewohner(1, "Berta", "w", 0, 1.0, 1.0,
                 {"saettigung": 90.0, "durst": 90.0, "energie": 90.0, "gesundheit": 100.0}, {})
    assert gesundheit.leistung(b) == 1.0
    b.krankheit = 50.0
    assert gesundheit.leistung(b) == pytest.approx(0.75)
    b.beduerfnisse["gesundheit"] = 10.0
    assert gesundheit.leistung(b) == 0.25  # Untergrenze


# --- Unfall und Alter ----------------------------------------------------------------------


def test_unfall_nur_bei_gefaehrlicher_arbeit():
    w = welt(10)
    b = w.bewohner[1]
    gesundheit.verunglueckt(w, b, ImmerTreffer(), "säen", 1.0)
    assert b.beduerfnisse["gesundheit"] == 100.0
    gesundheit.verunglueckt(w, b, ImmerTreffer(), "holzen", 1.0)
    assert b.beduerfnisse["gesundheit"] < 100.0 and b.krankheit > 0
    assert b.letzter_unfall == w.tick
    assert any("beim Holzfällen" in e.text for e in w.neue_ereignisse)


def test_tod_nach_unfall_hat_ursache_unfall():
    w = welt(10)
    b = w.bewohner[1]
    b.letzter_unfall = w.tick - 5
    b.beduerfnisse["gesundheit"] = 0.0
    gesundheit.system_gesundheit(w, random.Random(1))
    assert b.todesursache == "unfall"


def test_altersrisiko():
    assert gesundheit.sterberisiko_alter_pro_jahr(30) == 0.0
    assert gesundheit.sterberisiko_alter_pro_jahr(50) == pytest.approx(0.01)
    assert gesundheit.sterberisiko_alter_pro_jahr(66) == pytest.approx(0.04)
    assert gesundheit.sterberisiko_alter_pro_jahr(200) == 1.0


def test_sehr_alte_sterben_an_altersschwaeche():
    w = welt(10)
    b = w.bewohner[1]
    b.geburtstick = w.tick - 120 * 360 * TAG  # 120 Jahre alt
    gesundheit.system_gesundheit(w, ImmerTreffer())
    assert not b.lebendig and b.todesursache == "alter"
