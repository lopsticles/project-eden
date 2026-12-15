from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from eden.config import DEFAULTS
from eden.server.app import erstelle_app
from eden.server.laufzeit import Laufzeit
from eden.simulation import eingriffe
from eden.simulation.erschaffung import neue_welt
from eden.simulation.messwerte import messen
from eden.simulation.schleife import Simulation
from eden.speicher import messwerte_lesen

TAG = 24


def test_messen():
    werte = messen(neue_welt(DEFAULTS["welt"]))
    assert werte["lebend"] == 20 and werte["verstorben"] == 0
    assert werte["nahrung"] == 3500 and werte["holz"] == 200
    assert werte["gesundheit"] == werte["gesundheit_min"] == 100
    assert werte["kranke"] == 0


def test_beliebtheit_je_bewohner():
    w = neue_welt(DEFAULTS["welt"])
    assert not any(k.startswith("ansehen_") for k in messen(w))  # noch kennt niemand jemanden
    a, b, c = sorted(w.bewohner)[:3]
    w.bewohner[b].beziehungen[str(a)] = {"zuneigung": 0.4, "vertrauen": 0.0}
    w.bewohner[c].beziehungen[str(a)] = {"zuneigung": -0.2, "vertrauen": 0.0}
    werte = messen(w)
    assert werte[f"ansehen_{a}"] == 0.1
    assert [k for k in werte if k.startswith("ansehen_")] == [f"ansehen_{a}"]


def test_ein_messwert_je_tag(tmp_path: Path):
    pfad = tmp_path / "w.db"
    Simulation(neue_welt(DEFAULTS["welt"])).laufen(10 * TAG + 5, pfad)
    punkte = messwerte_lesen(pfad)
    assert [p["tick"] for p in punkte] == [t * TAG for t in range(11)]
    assert punkte[-1]["nahrung"] < punkte[0]["nahrung"]
    assert [p["tick"] for p in messwerte_lesen(pfad, ab_tick=8 * TAG)] == [8 * TAG, 9 * TAG, 10 * TAG]


def test_messwerte_veraendern_den_verlauf_nicht(tmp_path: Path):
    from eden.simulation.messwerte import system_messwerte
    from eden.simulation.schleife import STANDARD_SYSTEME

    mit = Simulation(neue_welt(DEFAULTS["welt"]))
    ohne = Simulation(neue_welt(DEFAULTS["welt"]),
                      systeme=[s for s in STANDARD_SYSTEME if s is not system_messwerte])
    mit.laufen(5 * TAG)
    ohne.laufen(5 * TAG)
    assert mit.welt.bewohner == ohne.welt.bewohner and mit.welt.orte == ohne.welt.orte


@pytest.fixture
def client(tmp_path: Path):
    pfad = tmp_path / "w.db"
    sim = Simulation(neue_welt(DEFAULTS["welt"]))
    sim.laufen(40 * TAG)
    eingriffe.duerre(sim.welt, tage=10)
    sim.laufen(20 * TAG, pfad)
    with TestClient(erstelle_app(Laufzeit(pfad, pausiert=True))) as c:
        yield c


def test_api_statistik(client):
    daten = client.get("/api/statistik").json()
    assert len(daten["punkte"]) == 61 and not daten["ausgeduennt"]
    assert daten["punkte"][0]["tick"] == 0 and daten["punkte"][-1]["tick"] == 60 * TAG
    assert [e["daten"]["eingriff"] for e in daten["eingriffe"]] == ["duerre"]


def test_api_statistik_ausgeduennt(client):
    daten = client.get("/api/statistik", params={"max_punkte": 10}).json()
    assert daten["ausgeduennt"] and len(daten["punkte"]) == 10
    assert daten["punkte"][-1]["tick"] == 60 * TAG  # neuester Punkt immer dabei
    ticks = [p["tick"] for p in daten["punkte"]]
    assert ticks == sorted(set(ticks))


def test_api_statistik_ab_tick(client):
    daten = client.get("/api/statistik", params={"ab_tick": 55 * TAG}).json()
    assert [p["tick"] // TAG for p in daten["punkte"]] == [55, 56, 57, 58, 59, 60]
    assert daten["eingriffe"] == []  # die Dürre war an Tag 40
