"""Phase 8.5: Fertigkeiten und Lehren."""

import random
from pathlib import Path

import pytest

from eden.config import DEFAULTS
from eden.simulation import arbeit, denken, fertigkeiten, kalender, kinder
from eden.simulation.erschaffung import neue_welt
from eden.speicher import laden, speichern

BERTA, ALRIK = 6, 17


def welt():
    return neue_welt(DEFAULTS["welt"])


def holzplatz(w):
    return next(o for o in w.orte.values() if o.art == "holzplatz")


def lager(w):
    return next(o for o in w.orte.values() if o.art == "lager")


def holzen(w, b, stunden=1):
    vorher = lager(w).vorrat["holz"]
    for _ in range(stunden):
        arbeit.arbeite(w, b, "holzen", holzplatz(w), 60)
    return lager(w).vorrat["holz"] - vorher


def test_startwerte_nach_alter_und_wiederholbar():
    w = welt()
    werte = [v for b in w.bewohner.values() for v in b.fertigkeiten.values()]
    assert len(werte) == 20 * len(fertigkeiten.ALLE) and all(0.05 <= v <= 0.9 for v in werte)
    assert 0.4 < sum(werte) / len(werte) < 0.6
    assert {b.id: b.fertigkeiten for b in welt().bewohner.values()} == {b.id: b.fertigkeiten for b in w.bewohner.values()}
    nach_alter = sorted(w.bewohner.values(), key=lambda b: kalender.alter(w, b.geburtstick))
    schnitt = [sum(b.fertigkeiten.values()) for b in nach_alter]
    assert sum(schnitt[-5:]) > sum(schnitt[:5])  # Ältere können im Schnitt mehr


def test_koennen_bestimmt_ertrag_und_waechst_mit_uebung():
    w = welt()
    b = w.bewohner[BERTA]
    b.persoenlichkeit["fleiss"] = 0.5
    b.fertigkeiten["holz"] = 0.0
    wenig = holzen(w, b)
    b.fertigkeiten["holz"] = 1.0
    viel = holzen(w, b)
    assert viel == pytest.approx(wenig * 1.25 / 0.75, rel=0.01)
    b.fertigkeiten["holz"] = 0.2
    holzen(w, b, 100)
    assert 0.2 < b.fertigkeiten["holz"] < 0.3
    assert b.fertigkeiten["feld"] == w.bewohner[BERTA].fertigkeiten["feld"]  # nur, was man übt


def test_alte_welt_ohne_fertigkeiten_bleibt_gleich():
    w = welt()
    b = w.bewohner[BERTA]
    b.fertigkeiten = {}
    assert fertigkeiten.faktor(b, "holzen") == 1.0
    holzen(w, b, 10)
    assert b.fertigkeiten == {}  # lernt nicht, Ertrag wie vor Phase 8.5
    assert fertigkeiten.text(w, b) == ""


def lehrstunde(lehren: bool, lehrer_kann=0.9, schueler_kann=0.1):
    w = welt()
    lehrer, schueler = w.bewohner[ALRIK], w.bewohner[BERTA]
    lehrer.fertigkeiten["holz"], schueler.fertigkeiten["holz"] = lehrer_kann, schueler_kann
    for x in (lehrer, schueler):
        x.x, x.y = holzplatz(w).x + 0.5, holzplatz(w).y + 0.5
        x.persoenlichkeit["fleiss"] = 0.5
    lehrer.plan = {"lehren": BERTA} if lehren else {}
    lehrer.taetigkeit = schueler.taetigkeit = "holzen"
    ertrag = holzen(w, schueler, 10)
    return schueler.fertigkeiten["holz"] - schueler_kann, ertrag, fertigkeiten.lehrer(w, schueler, "holzen")


def test_lehren_beschleunigt_lernen_und_kostet_ertrag():
    allein, ertrag_allein, kein = lehrstunde(False)
    gelehrt, ertrag_gelehrt, wer = lehrstunde(True)
    assert kein is None and wer is not None and wer.id == ALRIK
    assert gelehrt == pytest.approx(allein * fertigkeiten.LEHR_FAKTOR, rel=0.05)
    assert ertrag_gelehrt == pytest.approx(ertrag_allein * (1 - fertigkeiten.LEHR_KOSTEN), rel=0.01)
    _, _, niemand = lehrstunde(True, lehrer_kann=0.1, schueler_kann=0.5)  # wer es nicht besser kann
    assert niemand is None


def test_lehren_im_tagesplan():
    w = welt()
    b = w.bewohner[ALRIK]
    nutzer = denken.tagesplan_anfrage(w, b).nachrichten[1]["content"]
    assert "Was du kannst: Feldarbeit" in nutzer and "Wer im Dorf es am besten kann" in nutzer
    assert fertigkeiten.FELD_TEXT in nutzer
    assert denken.plan_pruefen(w, b, {"tun": "holzen", "lehren": "Berta"}, 0)["lehren"] == BERTA
    plan = denken.plan_pruefen(w, b, {"tun": "holzen", "lehren": "Zeus"}, 0)
    assert plan["lehren"] is None and "gibt es nicht" in plan["abgelehnt"]


def test_neugeborene_beginnen_bei_null(tmp_path: Path):
    w = welt()
    berta = w.bewohner[BERTA]
    berta.familie["schwanger"] = {"vater": ALRIK, "seit": 0}
    kind = kinder.geburt(w, berta, random.Random(1))
    assert kind.fertigkeiten == fertigkeiten.neugeboren() and set(kind.fertigkeiten) == set(fertigkeiten.ALLE)
    speichern(w, tmp_path / "w.db")
    assert laden(tmp_path / "w.db").bewohner[kind.id].fertigkeiten == kind.fertigkeiten
