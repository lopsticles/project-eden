from pathlib import Path

import pytest

from eden.config import DEFAULTS
from eden.simulation import handeln, karte, wege
from eden.simulation.erschaffung import STARTVORRAT, neue_welt
from eden.simulation.modell import Bewohner
from eden.simulation.schleife import Simulation
from eden.speicher import laden


def welt(startwert: int = 4711):
    return neue_welt({**DEFAULTS["welt"], "startwert": startwert})


def ort(w, art):
    return next(o for o in w.orte.values() if o.art == art)


def bewohner(taetigkeit="frei", **werte) -> Bewohner:
    start = {"saettigung": 100.0, "durst": 100.0, "energie": 100.0, "gesundheit": 100.0}
    return Bewohner(1, "Berta", "w", 0, 1.0, 1.0, {**start, **werte}, {}, taetigkeit=taetigkeit)


# --- Entscheidungen -----------------------------------------------------------------------


def test_versorgt_am_tag_frei():
    assert handeln.entscheide(bewohner(), nacht=False, essen_da=True) is None


def test_nachts_schlafen():
    assert handeln.entscheide(bewohner(), nacht=True, essen_da=True) == ("schlafen", "schlafplatz")


def test_dringenderes_zuerst():
    b = bewohner(durst=35.0, saettigung=20.0)
    assert handeln.entscheide(b, nacht=False, essen_da=True) == ("essen", "lager")
    assert handeln.entscheide(b, nacht=False, essen_da=False) == ("trinken", "brunnen")


def test_nachts_nur_im_notfall_aufstehen():
    schlafend = bewohner("schlafen", durst=30.0)
    assert handeln.entscheide(schlafend, nacht=True, essen_da=True)[0] == "schlafen"
    schlafend.beduerfnisse["durst"] = 10.0
    assert handeln.entscheide(schlafend, nacht=True, essen_da=True)[0] == "trinken"


def test_vor_dem_schlafen_noch_trinken():
    assert handeln.entscheide(bewohner(durst=65.0), nacht=True, essen_da=True)[0] == "trinken"
    assert handeln.entscheide(bewohner(durst=75.0), nacht=True, essen_da=True)[0] == "schlafen"


def test_risikofreude_verschiebt_schwelle():
    vorsichtig, mutig = bewohner(durst=45.0), bewohner(durst=45.0)
    vorsichtig.persoenlichkeit["risikofreude"] = 0.0  # trinkt schon unter 50
    mutig.persoenlichkeit["risikofreude"] = 1.0  # erst unter 30
    assert handeln.entscheide(vorsichtig, nacht=False, essen_da=True)[0] == "trinken"
    assert handeln.entscheide(mutig, nacht=False, essen_da=True) is None


def test_tagsueber_ausschlafen():
    b = bewohner(taetigkeit="schlafen", energie=70.0)
    assert handeln.entscheide(b, nacht=False, essen_da=True)[0] == "schlafen"
    b.beduerfnisse["energie"] = 95.0
    assert handeln.entscheide(b, nacht=False, essen_da=True) is None


# --- Wege ---------------------------------------------------------------------------------


@pytest.mark.parametrize("startwert", (1, 2, 3, 42, 4711))
def test_weg_zu_jedem_ort_ohne_wasser(startwert):
    w = welt(startwert)
    brunnen = ort(w, "brunnen")
    for ziel in w.orte.values():
        x, y = brunnen.x + 0.5, brunnen.y + 0.5
        for _ in range(200):
            x, y, angekommen = wege.gehe(w.karte, x, y, (ziel.x, ziel.y), 1)
            assert karte.ist_begehbar(w.karte, x, y)
            if angekommen:
                break
        assert angekommen, f"{ziel.name} nicht erreicht"


def test_weg_ueber_die_bruecke():
    w = welt()
    zeile = next(y for y, z in enumerate(w.karte) if karte.BRUECKE in z)
    ufer = w.karte[zeile].index(karte.BRUECKE) + 4  # hinter der Brücke
    x, y, ueber_bruecke = ort(w, "brunnen").x + 0.5, ort(w, "brunnen").y + 0.5, False
    for _ in range(100):
        x, y, angekommen = wege.gehe(w.karte, x, y, (ufer, zeile), 1)
        ueber_bruecke |= karte.gelaende(w.karte, x, y) == karte.BRUECKE
        if angekommen:
            break
    assert angekommen and ueber_bruecke


# --- Im Dorf ------------------------------------------------------------------------------


def test_drei_wochen_gesund_mit_vorrat():
    sim = Simulation(welt())
    sim.laufen(21 * 24)
    for b in sim.welt.bewohner.values():
        assert b.beduerfnisse["gesundheit"] >= 95, b
        assert b.beduerfnisse["durst"] > 0 and b.beduerfnisse["saettigung"] > 0
    verbraucht = STARTVORRAT["nahrung"] - ort(sim.welt, "lager").vorrat["nahrung"]
    assert 250 < verbraucht < 500  # etwa 15–20 Portionen am Tag für 20 Bewohner


def test_nachts_schlafen_alle_am_lagerfeuer():
    sim = Simulation(welt())
    sim.laufen(2 * 24 + 2)  # 02:00 in der zweiten Nacht
    feuer = ort(sim.welt, "schlafplatz")
    for b in sim.welt.bewohner.values():
        assert b.taetigkeit == "schlafen"
        assert wege.schritte_bis(sim.welt.karte, (b.x, b.y), (feuer.x, feuer.y)) == 0


def test_ohne_nahrung_kommt_der_hunger(tmp_path: Path):
    """Im Winter, mit leerem Lager: kein Sammeln, keine Ernte – Hunger."""
    w = welt()
    w.tick = 270 * 24  # Winteranfang
    ort(w, "lager").vorrat["nahrung"] = 0.0
    sim = Simulation(w)
    sim.laufen(10 * 24, tmp_path / "w.db")
    assert ort(sim.welt, "lager").vorrat["nahrung"] < 1
    lebende = [b for b in sim.welt.bewohner.values() if b.lebendig]
    assert all(b.beduerfnisse["saettigung"] == 0 for b in lebende)
    assert all(b.beduerfnisse["durst"] > 0 for b in lebende)  # Wasser gibt es
    geladen = laden(tmp_path / "w.db")
    assert geladen.orte == sim.welt.orte and geladen.bewohner == sim.welt.bewohner
