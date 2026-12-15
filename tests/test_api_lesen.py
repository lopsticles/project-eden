from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from eden.config import DEFAULTS
from eden.server.app import erstelle_app
from eden.server.laufzeit import Laufzeit
from eden.simulation import eingriffe
from eden.simulation.erschaffung import neue_welt
from eden.simulation.schleife import Simulation
from eden.speicher import laden, speichern

TAG = 24


@pytest.fixture
def client(tmp_path: Path):
    """Ein Server mit einer Welt, die schon ein halbes Jahr gelaufen ist (pausiert)."""
    pfad = tmp_path / "welt.db"
    Simulation(neue_welt(DEFAULTS["welt"])).laufen(180 * TAG + 10, pfad)
    laufzeit = Laufzeit(pfad, pausiert=True)
    with TestClient(erstelle_app(laufzeit)) as c:
        c.laufzeit = laufzeit
        yield c


def test_karte(client):
    karte = client.get("/api/karte").json()
    assert karte["breite"] == 64 and len(karte["zeilen"]) == 64
    assert all(len(z) == 64 for z in karte["zeilen"])
    assert karte["gelaende"]["~"] == "Fluss"
    arten = {o["art"] for o in karte["orte"]}
    assert {"brunnen", "lager", "schlafplatz", "feld"} <= arten
    felder = [o for o in karte["orte"] if o["art"] == "feld"]
    assert len(felder) == 2 and felder[0]["flaeche"]["zellen"] != felder[1]["flaeche"]["zellen"]
    for f in felder:
        fl = f["flaeche"]
        assert len(fl["zellen"]) == fl["breite"] * fl["hoehe"]  # Rechtecke
        assert all(karte["zeilen"][y][x] == '"' for x, y in fl["zellen"])
        assert fl["x"] <= f["x"] < fl["x"] + fl["breite"] and fl["y"] <= f["y"] < fl["y"] + fl["hoehe"]
    assert next(o for o in karte["orte"] if o["art"] == "lager")["flaeche"] is None
    lager = next(o for o in karte["orte"] if o["art"] == "lager")
    assert lager["vorrat"]["nahrung"] > 0


def test_bewohner_liste(client):
    liste = client.get("/api/bewohner").json()
    assert len(liste) == 20
    b = liste[0]
    assert set(b["beduerfnisse"]) == {"saettigung", "durst", "energie", "gesundheit"}
    assert b["zustand"] and b["taetigkeit"] and 16 <= b["alter"] <= 41


def test_bewohner_liste_nur_lebende(client):
    def toeten(welt):
        welt.bewohner[3].lebendig = False
        welt.bewohner[3].todestick = welt.tick
        welt.bewohner[3].todesursache = "unfall"
    client.laufzeit.mit_welt(toeten)
    assert len(client.get("/api/bewohner").json()) == 20
    lebende = client.get("/api/bewohner", params={"nur_lebende": True}).json()
    assert len(lebende) == 19 and all(b["lebendig"] for b in lebende)
    tot = client.get("/api/bewohner/3").json()
    assert tot["zustand"] == "verstorben (Unfall)" and tot["todesursache"] == "Unfall"
    assert tot["todeszeit"].startswith("Tag 181")


def test_bewohner_profil(client):
    profil = client.get("/api/bewohner/6").json()
    assert profil["name"] == "Berta"
    assert set(profil["persoenlichkeit"]) == {"offenheit", "vertraeglichkeit", "fleiss",
                                              "risikofreude"}
    assert 0.8 <= profil["konstitution"] <= 1.2
    assert profil["geboren"] == "vor Beginn der Welt"
    assert profil["namen"]["fleiss"] == "Fleiß"
    assert profil["ereignisse"], "Berta hat mindestens Geburtstag gehabt"
    assert all(6 in e["beteiligte"] for e in profil["ereignisse"])
    assert client.get("/api/bewohner/6", params={"ereignisse": 0}).json()["ereignisse"] == []


def test_unbekannter_bewohner(client):
    assert client.get("/api/bewohner/999").status_code == 404


def test_protokoll_filter(client):
    alle = client.get("/api/protokoll", params={"letzte": 5000}).json()
    assert alle[0]["text"].startswith("Die Welt Eden entsteht")
    assert [e["id"] for e in alle] == sorted(e["id"] for e in alle)

    letzte = client.get("/api/protokoll", params={"letzte": 3}).json()
    assert letzte == alle[-3:]

    neu = client.get("/api/protokoll", params={"nach_id": alle[-3]["id"]}).json()
    assert [e["id"] for e in neu] == [e["id"] for e in alle[-2:]]

    geburtstage = client.get("/api/protokoll", params={"art": "geburtstag"}).json()
    assert geburtstage and all(e["art"] == "geburtstag" for e in geburtstage)

    berta = client.get("/api/protokoll", params={"bewohner": 6}).json()
    assert berta and all(6 in e["beteiligte"] for e in berta)


def test_protokoll_enthaelt_ungespeicherte_ereignisse(client):
    """Was eben erst passiert ist (noch nicht gesichert), steht trotzdem im Protokoll."""
    client.laufzeit.mit_welt(lambda welt: eingriffe.vorrat(welt, nahrung=1))
    neueste = client.get("/api/protokoll", params={"letzte": 1}).json()[0]
    assert neueste["art"] == "eingriff" and neueste["id"] > 0


def test_lesen_veraendert_den_verlauf_nicht(tmp_path: Path):
    """API-Abfragen (die zwischendurch sichern) dürfen den Verlauf nicht beeinflussen."""
    a, b = tmp_path / "a.db", tmp_path / "b.db"
    for pfad in (a, b):
        speichern(neue_welt(DEFAULTS["welt"]), pfad)

    laufzeit = Laufzeit(a, pausiert=True)
    with TestClient(erstelle_app(laufzeit)) as c:
        for _ in range(40):
            laufzeit.mit_welt(lambda welt: Simulation(welt).tick())
            c.get("/api/protokoll")
            c.get("/api/bewohner/1")
    Simulation(laden(b)).laufen(40, b)
    assert laden(a) == laden(b)


# --- Weboberfläche -------------------------------------------------------------------------


def test_weboberflaeche_wird_ausgeliefert(client):
    seite = client.get("/2d")
    assert seite.status_code == 200 and "PROJECT EDEN" in seite.text
    assert 'rel="icon"' in seite.text
    for datei, typ in (("app.js", "javascript"), ("karte.js", "javascript"), ("stil.css", "css"),
                       ("favicon.svg", "svg")):
        antwort = client.get(f"/{datei}")
        assert antwort.status_code == 200 and typ in antwort.headers["content-type"], datei
    assert client.get("/gibtsnicht.js").status_code == 404


def test_live_enthaelt_felder(client):
    with client.websocket_connect("/api/live") as ws:
        hallo = ws.receive_json()
    assert len(hallo["felder"]) == 2
    assert all(set(f) == {"aussaat", "ertrag"} for f in hallo["felder"].values())


def test_protokoll_mehrere_arten(client):
    mehrere = client.get("/api/protokoll", params=[("art", "geburtstag"), ("art", "jahreszeit"),
                                                     ("letzte", 5000)]).json()
    arten = {e["art"] for e in mehrere}
    assert arten == {"geburtstag", "jahreszeit"}


def test_protokoll_zurueckblaettern(client):
    alle = client.get("/api/protokoll", params={"letzte": 5000}).json()
    seite1 = client.get("/api/protokoll", params={"letzte": 5}).json()
    seite2 = client.get("/api/protokoll", params={"letzte": 5, "vor_id": seite1[0]["id"]}).json()
    assert seite2 + seite1 == alle[-10:]  # lückenlos und ohne Doppelte aneinander


def test_ansichten_2d_und_3d(tmp_path, monkeypatch):
    """„/“ führt zur 3D-Ansicht, wenn sie gebaut ist – sonst (oder mit startseite = "2d") zur 2D-Seite."""
    from eden.server import app as app_modul

    speichern(neue_welt(DEFAULTS["welt"]), tmp_path / "w.db")
    leer = tmp_path / "ohne3d"
    leer.mkdir()
    monkeypatch.setattr(app_modul, "WEB3D", leer)
    with TestClient(erstelle_app(Laufzeit(tmp_path / "w.db", pausiert=True))) as c:
        assert "PROJECT EDEN" in c.get("/").text  # ohne 3D-Export: direkt die 2D-Seite
        assert c.get("/3d/").status_code == 404

    gebaut = tmp_path / "web3d"
    gebaut.mkdir()
    (gebaut / "index.html").write_text("<title>Eden 3D</title>")
    (gebaut / "index.wasm").write_bytes(b"\0asm")
    monkeypatch.setattr(app_modul, "WEB3D", gebaut)
    with TestClient(erstelle_app(Laufzeit(tmp_path / "w.db", pausiert=True))) as c:
        start = c.get("/", follow_redirects=False)
        assert start.status_code in (302, 307) and start.headers["location"] == "3d/"
        assert "Eden 3D" in c.get("/").text and "Eden 3D" in c.get("/3d").text
        assert c.get("/3d/index.wasm").headers["content-type"] == "application/wasm"
        assert "PROJECT EDEN" in c.get("/2d").text
        assert c.head("/3d/").status_code == 200  # damit zeigt die 2D-Seite den Link zur 3D-Ansicht

    konfig = {"server": {"startseite": "2d"}}
    with TestClient(erstelle_app(Laufzeit(tmp_path / "w.db", pausiert=True, config=konfig))) as c:
        assert "PROJECT EDEN" in c.get("/").text


def test_aemter_und_ansehen(client):
    def setzen(welt):
        welt.aufzeichnungen["aemter"] = {"erzähler": {"amt": "Erzähler", "wer": 6, "seit": welt.tick - 30,
                                                      "versammlung": 7}}
    client.laufzeit.mit_welt(setzen)
    profil = client.get("/api/bewohner/6").json()
    assert profil["aemter"] == ["Erzähler"]
    assert (profil["ansehen"] is None) == (profil["ansehen_wert"] is None)
    g = client.get("/api/gesellschaft").json()
    assert [(a["amt"], a["wer"], a["name"], a["versammlung"]) for a in g["aemter"]] == [("Erzähler", 6, "Berta", 7)]
    assert g["aemter_max"] == 6
    assert client.get("/api/bewohner/7").json()["aemter"] == []
