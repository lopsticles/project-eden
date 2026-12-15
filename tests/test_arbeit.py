import pytest

from eden.config import DEFAULTS
from eden.simulation import arbeit, kalender
from eden.simulation import beduerfnisse as bd
from eden.simulation.erschaffung import neue_welt
from eden.simulation.modell import Bewohner
from eden.simulation.schleife import Simulation

TAG = 24


def welt(tag: int = 0):
    w = neue_welt(DEFAULTS["welt"])
    w.tick = tag * TAG
    return w


def ort(w, art):
    return next(o for o in w.orte.values() if o.art == art)


def felder(w):
    return [o for o in w.orte.values() if o.art == "feld"]


def bewohner(fleiss: float) -> Bewohner:
    werte = {"saettigung": 100.0, "durst": 100.0, "energie": 100.0, "gesundheit": 100.0}
    return Bewohner(1, "Berta", "w", 0, 1.0, 1.0, werte, {"fleiss": fleiss})


# --- Was ist zu tun? ----------------------------------------------------------------------


def test_fruehling_erst_saeen():
    assert arbeit.waehle_arbeit(welt(0))[0] == "säen"


def test_herbst_ernten_wenn_reif():
    w = welt(180)
    assert arbeit.waehle_arbeit(w)[0] != "ernten"
    felder(w)[0].vorrat["ertrag"] = 100.0
    assert arbeit.waehle_arbeit(w) == ("ernten", felder(w)[0])


def test_danach_holz_dann_sammeln_dann_stein():
    w = welt(100)  # Sommer, nichts auf den Feldern zu tun
    lager = ort(w, "lager")
    assert arbeit.waehle_arbeit(w)[0] == "holzen"
    lager.vorrat["holz"] = arbeit.HOLZ_ZIEL
    lager.vorrat["nahrung"] = 10.0
    assert arbeit.waehle_arbeit(w)[0] == "sammeln"
    lager.vorrat["nahrung"] = 5000.0
    assert arbeit.waehle_arbeit(w)[0] == "steine"
    lager.vorrat["stein"] = arbeit.STEIN_ZIEL
    assert arbeit.waehle_arbeit(w) is None


def test_im_winter_wird_nicht_gesammelt():
    w = welt(300)
    lager = ort(w, "lager")
    lager.vorrat.update(holz=arbeit.HOLZ_ZIEL, nahrung=0.0, stein=arbeit.STEIN_ZIEL)
    assert arbeit.waehle_arbeit(w) is None


# --- Fleiß ---------------------------------------------------------------------------------


def test_fleissige_arbeiten_laenger():
    faul, fleissig = bewohner(0.0), bewohner(1.0)
    stunden_faul = [h for h in range(24) if arbeit.arbeitszeit(faul, h)]
    stunden_fleissig = [h for h in range(24) if arbeit.arbeitszeit(fleissig, h)]
    assert stunden_faul == list(range(9, 15))
    assert stunden_fleissig == list(range(7, 19))


def test_fleissige_schaffen_mehr():
    w = welt(100)
    lager = ort(w, "lager")
    lager.vorrat["holz"] = 0.0
    arbeit.arbeite(w, bewohner(0.0), "holzen", ort(w, "holzplatz"), 60)
    faul = lager.vorrat["holz"]
    lager.vorrat["holz"] = 0.0
    arbeit.arbeite(w, bewohner(1.0), "holzen", ort(w, "holzplatz"), 60)
    assert lager.vorrat["holz"] == pytest.approx(faul * 1.25 / 0.75)


# --- Wirtschaftsjahr ----------------------------------------------------------------------


def test_ein_ganzes_jahr():
    sim = Simulation(welt())
    sim.laufen(10 * TAG)
    assert all(f.vorrat["aussaat"] == 100 for f in felder(sim.welt))
    sim.laufen(170 * TAG)  # bis Herbstanfang: Felder voll gewachsen
    assert all(f.vorrat["ertrag"] == pytest.approx(arbeit.VOLLER_ERTRAG, rel=0.01)
               for f in felder(sim.welt))
    sim.laufen(30 * TAG)  # Ernte eingebracht
    assert ort(sim.welt, "lager").vorrat["nahrung"] > 6000
    sim.laufen(151 * TAG)  # über den Winter bis in den ersten Tag des neuen Jahres
    assert kalender.zeitpunkt(sim.welt.tick, TAG).jahr == 2
    assert any(f.vorrat["aussaat"] < 100 for f in felder(sim.welt))  # neue Saison begonnen
    for b in sim.welt.bewohner.values():
        assert b.beduerfnisse["gesundheit"] == 100.0, b.name
    arten = [e.art for e in sim.welt.neue_ereignisse]
    assert arten.count("ernte") == 2  # beide Felder eingebracht, nichts verdorben
    assert arten.count("feld") >= 2  # beide Felder im ersten Jahr bestellt


def test_unbestelltes_feld_traegt_nichts():
    w = welt(90)  # Sommeranfang, nichts gesät
    for f in felder(w):
        f.vorrat["aussaat"] = 0.0
    sim = Simulation(w, systeme=(arbeit.system_wirtschaftsjahr,))
    sim.laufen(90 * TAG)
    assert all(f.vorrat["ertrag"] == 0 for f in felder(sim.welt))


def test_halb_bestellt_halber_ertrag():
    w = welt(90)
    for f in felder(w):
        f.vorrat["aussaat"] = 50.0
    Simulation(w, systeme=(arbeit.system_wirtschaftsjahr,)).laufen(90 * TAG)
    assert all(f.vorrat["ertrag"] == pytest.approx(arbeit.VOLLER_ERTRAG / 2) for f in felder(w))


def test_nicht_geerntetes_verdirbt_im_winter():
    w = welt(269)
    felder(w)[0].vorrat["ertrag"] = 500.0
    Simulation(w, systeme=(arbeit.system_wirtschaftsjahr,)).laufen(2 * TAG)
    assert felder(w)[0].vorrat["ertrag"] == 0
    assert any("verderben 500" in e.text for e in w.neue_ereignisse)


def test_ohne_holz_friert_man_im_winter():
    w = welt(300)
    assert not arbeit.ist_kalt(w)
    ort(w, "lager").vorrat["holz"] = 0.0
    assert arbeit.ist_kalt(w)
    warm, kalt = bewohner(0.5), bewohner(0.5)
    warm.beduerfnisse["energie"] = kalt.beduerfnisse["energie"] = 20.0
    bd.aktualisiere(warm, 4, im_schlaf=True, kalt=False)
    bd.aktualisiere(kalt, 4, im_schlaf=True, kalt=True)
    assert warm.beduerfnisse["energie"] == pytest.approx(48.0)
    assert kalt.beduerfnisse["energie"] == pytest.approx(34.0)
