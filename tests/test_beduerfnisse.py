import pytest

from eden.config import DEFAULTS
from eden.simulation import beduerfnisse as bd
from eden.simulation.erschaffung import neue_welt
from eden.simulation.modell import Bewohner
from eden.simulation.schleife import Simulation


def bewohner(**werte) -> Bewohner:
    start = {"saettigung": 100.0, "durst": 100.0, "energie": 100.0, "gesundheit": 100.0}
    return Bewohner(1, "Berta", "w", 0, 1.0, 1.0, {**start, **werte}, {})


def test_wach_sinken_alle_bedarfe():
    b = bewohner()
    bd.aktualisiere(b, stunden=10, im_schlaf=False)
    assert b.beduerfnisse["saettigung"] == pytest.approx(85.0)
    assert b.beduerfnisse["durst"] == pytest.approx(75.0)
    assert b.beduerfnisse["energie"] == pytest.approx(60.0)
    assert b.beduerfnisse["gesundheit"] == 100.0


def test_schlaf_gibt_energie():
    b = bewohner(energie=30.0)
    bd.aktualisiere(b, stunden=10, im_schlaf=True)
    assert b.beduerfnisse["energie"] == pytest.approx(100.0)  # begrenzt auf 100
    assert b.beduerfnisse["saettigung"] == pytest.approx(94.0)


def test_mangel_schadet_der_gesundheit():
    b = bewohner(saettigung=0.0, durst=0.0)
    bd.aktualisiere(b, stunden=4, im_schlaf=False)
    assert b.beduerfnisse["gesundheit"] == pytest.approx(100 - (0.17 + 1.2) * 4)
    bd.aktualisiere(b, stunden=100, im_schlaf=False)
    assert b.beduerfnisse["gesundheit"] == 0.0  # nie unter 0


def test_erholung_nur_wenn_versorgt():
    b = bewohner(gesundheit=50.0)
    bd.aktualisiere(b, stunden=10, im_schlaf=False)
    assert b.beduerfnisse["gesundheit"] == pytest.approx(52.0)
    knapp = bewohner(gesundheit=50.0, durst=40.0)
    bd.aktualisiere(knapp, stunden=10, im_schlaf=False)
    assert knapp.beduerfnisse["gesundheit"] == pytest.approx(50.0)


def test_meldung_nur_beim_unterschreiten():
    b = bewohner(saettigung=26.0)
    assert bd.aktualisiere(b, stunden=1, im_schlaf=False) == ["Berta hat Hunger."]
    assert bd.aktualisiere(b, stunden=1, im_schlaf=False) == []


def test_ohne_handeln_verfallen_alle_innerhalb_einer_woche():
    """Nur das Bedürfnis-System, ohne Essen, Trinken, Schlafen: nach einer Woche alle krank."""
    sim = Simulation(neue_welt(DEFAULTS["welt"]), systeme=(bd.system_beduerfnisse,))
    sim.laufen(24)
    assert all(b.beduerfnisse["gesundheit"] == 100.0 for b in sim.welt.bewohner.values())
    sim.laufen(6 * 24)
    for b in sim.welt.bewohner.values():
        assert b.beduerfnisse["durst"] == 0.0
        assert b.beduerfnisse["gesundheit"] < 20.0
    texte = [e.text for e in sim.welt.neue_ereignisse if e.art == "beduerfnis"]
    assert sum("hat Durst" in t for t in texte) == 20  # jeder genau einmal
    assert sum("schwer krank" in t for t in texte) == 20
