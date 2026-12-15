from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from eden.config import DEFAULTS
from eden.server.app import SCHLUESSEL_HEADER, erstelle_app
from eden.server.laufzeit import Laufzeit
from eden.simulation.erschaffung import neue_welt
from eden.speicher import ereignisse_lesen, laden, speichern

SCHLUESSEL = "geheim-123"


@pytest.fixture
def pfad(tmp_path: Path) -> Path:
    p = tmp_path / "welt.db"
    speichern(neue_welt(DEFAULTS["welt"]), p)
    return p


def client(pfad: Path, **optionen) -> TestClient:
    return TestClient(erstelle_app(Laufzeit(pfad, pausiert=True), **optionen))


# --- Zugangsschlüssel ----------------------------------------------------------------------


def test_ohne_schluessel_darf_jeder(pfad: Path):
    with client(pfad) as c:
        assert c.get("/api/rechte").json() == {"darf_steuern": True, "schluessel_noetig": False}
        assert c.post("/api/steuerung", json={"aktion": "weiter"}).status_code == 200


def test_mit_schluessel_nur_mit_schluessel(pfad: Path):
    # Der TestClient gilt nicht als „lokal“ – wie ein anderer Rechner im Netz.
    with client(pfad, schluessel=SCHLUESSEL) as c:
        assert c.get("/api/rechte").json() == {"darf_steuern": False, "schluessel_noetig": True}
        assert c.post("/api/steuerung", json={"aktion": "weiter"}).status_code == 401
        assert c.post("/api/eingriff", json={"art": "regen"}).status_code == 401
        falsch = {SCHLUESSEL_HEADER: "falsch"}
        assert c.post("/api/steuerung", json={"aktion": "weiter"}, headers=falsch).status_code == 401

        richtig = {SCHLUESSEL_HEADER: SCHLUESSEL}
        assert c.get("/api/rechte", headers=richtig).json()["darf_steuern"] is True
        assert c.post("/api/steuerung", json={"aktion": "weiter"}, headers=richtig).status_code == 200
        # Zuschauen bleibt frei
        assert c.get("/api/status").status_code == 200
        assert c.get("/api/bewohner").status_code == 200
        with c.websocket_connect("/api/live") as ws:
            assert ws.receive_json()["typ"] == "hallo"


def test_lokal_ohne_schluessel(pfad: Path):
    app = erstelle_app(Laufzeit(pfad, pausiert=True), schluessel=SCHLUESSEL)
    with TestClient(app, client=("127.0.0.1", 50000)) as c:
        assert c.get("/api/rechte").json()["darf_steuern"] is True
        assert c.post("/api/steuerung", json={"aktion": "pause"}).status_code == 200


def test_schluessel_pflicht_auch_lokal(pfad: Path):
    app = erstelle_app(Laufzeit(pfad, pausiert=True), schluessel=SCHLUESSEL, lokal_vertrauen=False)
    with TestClient(app, client=("127.0.0.1", 50000)) as c:
        assert c.post("/api/steuerung", json={"aktion": "pause"}).status_code == 401


# --- Eingriffe über die API ----------------------------------------------------------------


def test_eingriffe_ueber_api(pfad: Path):
    with client(pfad) as c:
        antwort = c.post("/api/eingriff", json={"art": "duerre", "tage": 20, "staerke": 0.5})
        assert antwort.status_code == 200
        assert "Dürre" in antwort.json()["text"]
        assert antwort.json()["status"]["lage"]["duerre"]["staerke"] == 0.5

        assert c.post("/api/eingriff", json={"art": "regen"}).status_code == 200
        regen = c.post("/api/eingriff", json={"art": "regen"})  # keine Dürre mehr
        assert regen.status_code == 400 and "keine Dürre" in regen.json()["detail"]

        assert c.post("/api/eingriff", json={"art": "seuche", "anteil": 0.25}).status_code == 200
        assert c.post("/api/eingriff", json={"art": "vorrat", "nahrung": 100, "holz": -50}).status_code == 200
        assert c.post("/api/eingriff", json={"art": "vorrat"}).status_code == 400  # nichts angegeben

    welt = laden(pfad)  # sofort gesichert
    assert sum(b.krankheit > 0 for b in welt.bewohner.values()) == 5
    lager = next(o for o in welt.orte.values() if o.art == "lager")
    assert lager.vorrat["nahrung"] == 3600 and lager.vorrat["holz"] == 150
    arten = [e.daten.get("eingriff") for e in ereignisse_lesen(pfad) if e.art == "eingriff"]
    assert arten == ["duerre", "regen", "seuche", "vorrat"]


@pytest.mark.parametrize("anfrage", [
    {"art": "erdbeben"},
    {"art": "duerre", "staerke": 2},
    {"art": "duerre", "tage": 0},
    {"art": "seuche", "anteil": 0},
])
def test_ungueltige_eingriffe(pfad: Path, anfrage):
    with client(pfad) as c:
        assert c.post("/api/eingriff", json=anfrage).status_code == 422
