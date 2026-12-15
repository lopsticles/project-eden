from pathlib import Path

import pytest

from eden.__main__ import main
from eden.config import DEFAULTS
from eden.simulation import arbeit, eingriffe
from eden.simulation import beduerfnisse as bd
from eden.simulation.erschaffung import neue_welt
from eden.simulation.schleife import Simulation
from eden.speicher import ereignisse_lesen, laden

TAG = 24


def welt(tag: int = 0):
    w = neue_welt(DEFAULTS["welt"])
    w.tick = tag * TAG
    return w


def lager(w):
    return next(o for o in w.orte.values() if o.art == "lager")


def felder(w):
    return [o for o in w.orte.values() if o.art == "feld"]


# --- Dürre ---------------------------------------------------------------------------------


def test_duerre_mindert_wachstum():
    w = welt(90)  # Sommeranfang
    for f in felder(w):
        f.vorrat["aussaat"] = 100.0
    eingriffe.duerre(w, tage=90, staerke=0.7)
    Simulation(w, systeme=(eingriffe.system_lage, arbeit.system_wirtschaftsjahr)).laufen(90 * TAG)
    for f in felder(w):
        assert f.vorrat["ertrag"] == pytest.approx(arbeit.VOLLER_ERTRAG * 0.3, rel=0.01)


def test_duerre_endet_von_selbst():
    w = welt(10)
    eingriffe.duerre(w, tage=5)
    assert eingriffe.duerre_staerke(w) == 0.7
    Simulation(w, systeme=(eingriffe.system_lage,)).laufen(5 * TAG + 1)
    assert eingriffe.duerre_staerke(w) == 0.0
    assert any(e.text == "Die Dürre ist vorüber." for e in w.neue_ereignisse)


def test_regen_beendet_duerre():
    w = welt(10)
    with pytest.raises(eingriffe.EingriffFehler):
        eingriffe.regen(w)
    eingriffe.duerre(w)
    eingriffe.regen(w)
    assert "duerre" not in w.lage


def test_duerre_macht_durstig():
    def durst_nach_10_stunden(hitze):
        b = welt().bewohner[1]
        bd.aktualisiere(b, 10, im_schlaf=False, hitze=hitze)
        return b.beduerfnisse["durst"]

    assert durst_nach_10_stunden(0.0) == pytest.approx(75.0)
    assert durst_nach_10_stunden(1.0) == pytest.approx(62.5)


@pytest.mark.parametrize("tage,staerke", [(0, 0.5), (10, 0.0), (10, 1.5)])
def test_duerre_ungueltig(tage, staerke):
    with pytest.raises(eingriffe.EingriffFehler):
        eingriffe.duerre(welt(), tage, staerke)


# --- Seuche --------------------------------------------------------------------------------


def test_seuche_trifft_anteil_und_ist_wiederholbar():
    a, b = welt(10), welt(10)
    eingriffe.seuche(a, 0.5)
    eingriffe.seuche(b, 0.5)
    kranke = [x.id for x in a.bewohner.values() if x.krankheit > 0]
    assert len(kranke) == 10
    assert kranke == [x.id for x in b.bewohner.values() if x.krankheit > 0]
    assert all(40 <= a.bewohner[i].krankheit <= 70 for i in kranke)


def test_seuche_verlaeuft_bei_versorgung_glimpflich():
    w = welt(10)
    eingriffe.seuche(w, 1.0)
    Simulation(w).laufen(20 * TAG)
    assert all(b.lebendig for b in w.bewohner.values())
    assert all(b.krankheit == 0 for b in w.bewohner.values())


# --- Vorrat --------------------------------------------------------------------------------


def test_vorrat_auffuellen_und_pluendern():
    w = welt()
    eingriffe.vorrat(w, nahrung=500, holz=-1000)
    assert lager(w).vorrat["nahrung"] == 4000.0
    assert lager(w).vorrat["holz"] == 0.0  # nie unter 0
    with pytest.raises(eingriffe.EingriffFehler):
        eingriffe.vorrat(w)


# --- Protokoll, Speichern, Kommandozeile ---------------------------------------------------


def test_eingriffe_im_protokoll_mit_werten():
    w = welt(10)
    eingriffe.duerre(w, tage=30, staerke=0.5)
    e = next(e for e in w.neue_ereignisse if e.art == "eingriff")
    assert e.tick == 10 * TAG
    assert e.daten == {"eingriff": "duerre", "tage": 30, "staerke": 0.5}


def test_kommandozeile(tmp_path: Path, capsys):
    db = str(tmp_path / "w.db")
    main(["neu", "--datei", db])
    assert main(["eingriff", "duerre", "--datei", db, "--tage", "20", "--staerke", "0.6"]) == 0
    assert laden(db).lage["duerre"]["staerke"] == 0.6
    main(["status", "--datei", db])
    assert "Dürre (60%), noch 20 Tage" in capsys.readouterr().out
    assert main(["eingriff", "regen", "--datei", db]) == 0
    assert main(["eingriff", "regen", "--datei", db]) == 1  # keine Dürre mehr
    assert main(["eingriff", "vorrat", "--datei", db, "--nahrung", "100"]) == 0
    assert main(["eingriff", "seuche", "--datei", db, "--anteil", "0.25"]) == 0
    arten = [e.daten.get("eingriff") for e in ereignisse_lesen(db) if e.art == "eingriff"]
    assert arten == ["duerre", "regen", "vorrat", "seuche"]
    assert sum(b.krankheit > 0 for b in laden(db).bewohner.values()) == 5


# --- Aufräumen -------------------------------------------------------------------------------

def test_leere_baustellen_entfernen():
    from eden.simulation import bauen

    w = welt(3)
    b = next(iter(w.bewohner.values()))
    feuer = next(o for o in w.orte.values() if o.name == "Lagerfeuer")
    nahe = (feuer.x, feuer.y)
    leer = bauen.anlegen(w, b, bauen.KATALOG["haus"], "Heim (Jost)", nahe, [])
    mit_holz = bauen.anlegen(w, b, bauen.KATALOG["haus"], "Heim (Hedwig)", nahe, [])
    mit_holz.bau["material"]["holz"] = 22.0
    privat = bauen.anlegen(w, b, bauen.KATALOG["haus"], "Haus von Jakob", nahe, [b.id])
    privat.bau["material"]["holz"] = 100.0
    begonnen = bauen.anlegen(w, b, bauen.KATALOG["hütte"], "Hütte", nahe, [])
    begonnen.bau["fortschritt"] = 0.05
    b.plan["bau"] = {"ort": leer.id, "material": "habe"}
    holz = lager(w).vorrat.get("holz", 0.0)
    text = eingriffe.baustellen_entfernen(w)
    assert leer.id not in w.orte and mit_holz.id not in w.orte
    assert privat.id in w.orte and begonnen.id in w.orte
    assert lager(w).vorrat["holz"] == holz + 22.0 and b.plan["bau"] is None
    assert "2 kaum begonnene Baustellen" in text
    with pytest.raises(eingriffe.EingriffFehler):
        eingriffe.baustellen_entfernen(w)


def test_doppelte_regeln_streichen():
    from eden.simulation import versammlung

    w = welt(3)
    texte = ["Wer Steine aus dem Lager nimmt, muss es vorher absprechen.",
             "Wer Steine aus dem Lager nimmt, muss es vorher ansagen.",
             "Nachts brennt immer ein Feuer.",
             "Wer Steine aus dem Lager nimmt, muss es vorher absprechen."]
    w.regeln.extend({"id": i, "text": t, "von": 1, "tick": 0, "aufgehoben": None}
                    for i, t in enumerate(texte, 1))
    text = eingriffe.doppelte_regeln(w)
    assert [r["id"] for r in versammlung.aktive_regeln(w)] == [1, 3]
    assert "2 (wie 1)" in text and "4 (wie 1)" in text


def test_alle_regeln_aufheben():
    from eden.simulation import versammlung

    w = welt(3)
    w.regeln.extend({"id": i, "text": f"Regel {i}", "von": 1, "tick": 0, "aufgehoben": None} for i in (1, 2))
    text = eingriffe.alle_regeln(w)
    assert versammlung.aktive_regeln(w) == [] and "Alle 2 Dorfregeln" in text
    with pytest.raises(eingriffe.EingriffFehler):
        eingriffe.alle_regeln(w)


def test_baustellen_umbenennen():
    from eden.simulation import bauen

    w = welt(3)
    b = next(iter(w.bewohner.values()))
    feuer = next(o for o in w.orte.values() if o.name == "Lagerfeuer")
    a = bauen.anlegen(w, b, bauen.KATALOG["haus"], "Platzhalter", (feuer.x, feuer.y), [])
    zweit = bauen.anlegen(w, b, bauen.KATALOG["haus"], f"Haus von {b.name}", (feuer.x, feuer.y), [])
    a.name = b.name  # so hieß der Bau früher
    text = eingriffe.baustellen_umbenennen(w)
    assert a.name == f"Haus von {b.name} (2)" and zweit.name == f"Haus von {b.name}"
    assert f"„{b.name}“ heißt jetzt" in text
