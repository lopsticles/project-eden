import asyncio
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from eden.config import DEFAULTS
from eden.server.app import erstelle_app
from eden.server.laufzeit import Laufzeit
from eden.server.live import Abonnent
from eden.simulation import eingriffe
from eden.simulation.erschaffung import neue_welt
from eden.speicher import ereignisse_lesen, speichern


def naechste_ereignisse(ws) -> dict:
    """Der nächste Takt mit Ereignissen – davor kann ein leerer kommen (der erste nach „hallo“)."""
    while not (takt := ws.receive_json())["ereignisse"]:
        pass
    return takt


@pytest.fixture
def pfad(tmp_path: Path) -> Path:
    p = tmp_path / "welt.db"
    speichern(neue_welt(DEFAULTS["welt"]), p)
    return p


def test_hallo_liefert_volles_bild(pfad: Path):
    laufzeit = Laufzeit(pfad, pausiert=True)
    with TestClient(erstelle_app(laufzeit, live_intervall=0.02)) as client, \
            client.websocket_connect("/api/live") as ws:
        hallo = ws.receive_json()
        assert hallo["typ"] == "hallo"
        assert len(hallo["bewohner"]) == 20
        assert hallo["status"]["pausiert"] is True
        assert hallo["lager"]["nahrung"] == 3500
        assert hallo["letzte_id"] >= 1  # „Die Welt entsteht“ steht schon im Protokoll
        b = hallo["bewohner"][0]
        assert {"id", "name", "x", "y", "taetigkeit", "beduerfnisse", "zustand"} <= set(b)


def test_takte_und_ereignisse_vollstaendig_und_einmalig(pfad: Path):
    laufzeit = Laufzeit(pfad, tempo=200, pausiert=True)  # ~4 Stunden je Takt von 0,02 s
    with TestClient(erstelle_app(laufzeit, live_intervall=0.02)) as client, \
            client.websocket_connect("/api/live") as ws:
        hallo = ws.receive_json()
        client.post("/api/steuerung", json={"aktion": "weiter"})
        ticks, ereignisse = [], []
        while len(ticks) < 200 and (not ticks or ticks[-1] < 3 * 24):
            takt = ws.receive_json()
            assert takt["typ"] == "takt"
            ticks.append(takt["status"]["tick"])
            ereignisse += takt["ereignisse"]
        client.post("/api/steuerung", json={"aktion": "pause"})
        # Bis der „pausiert“-Takt kommt, können noch Takte mit weiteren Ereignissen eintreffen.
        while True:
            takt = ws.receive_json()
            ereignisse += takt["ereignisse"]
            if takt["status"]["pausiert"]:
                break

    assert len(ticks) >= 5, "zu wenige Takte"
    assert ticks == sorted(ticks) and ticks[-1] > ticks[0]
    ids = [e["id"] for e in ereignisse]
    assert ids == sorted(set(ids)), "Ereignisse doppelt oder in falscher Reihenfolge"
    erwartet = [e.id for e in ereignisse_lesen(pfad, nach_id=hallo["letzte_id"])]
    assert ids == erwartet, "Ereignisse fehlen"


def test_eingriff_erscheint_live(pfad: Path):
    laufzeit = Laufzeit(pfad, pausiert=True)
    with TestClient(erstelle_app(laufzeit, live_intervall=0.02)) as client, \
            client.websocket_connect("/api/live") as ws:
        ws.receive_json()
        laufzeit.mit_welt(lambda welt: eingriffe.duerre(welt, tage=10))
        takt = naechste_ereignisse(ws)
        assert [e["art"] for e in takt["ereignisse"]] == ["eingriff"]
        assert takt["status"]["lage"]["duerre"]["staerke"] == 0.7


def test_mehrere_zuschauer(pfad: Path):
    laufzeit = Laufzeit(pfad, pausiert=True)
    with TestClient(erstelle_app(laufzeit, live_intervall=0.02)) as client, \
            client.websocket_connect("/api/live") as a, client.websocket_connect("/api/live") as b:
        a.receive_json()
        b.receive_json()
        laufzeit.mit_welt(lambda welt: eingriffe.vorrat(welt, holz=5))
        assert naechste_ereignisse(a)["ereignisse"] == naechste_ereignisse(b)["ereignisse"]
        assert client.app.state.rundfunk.abonnenten.__len__() == 2


def test_nichts_neues_kein_takt(pfad: Path):
    laufzeit = Laufzeit(pfad, pausiert=True)
    app = erstelle_app(laufzeit, automatisch_starten=False)
    try:
        rundfunk = app.state.rundfunk
        assert rundfunk.takt() is not None  # erster Takt: alles ist neu
        assert rundfunk.takt() is None  # pausiert, nichts passiert
        laufzeit.setze_tempo(5)
        assert rundfunk.takt() is not None  # Tempo geändert
    finally:
        laufzeit.beenden()


def test_langsamer_zuschauer_verliert_keine_ereignisse():
    async def ablauf():
        abo = Abonnent()
        abo.zustellen({"status": {"tick": 1}, "ereignisse": [{"id": 1}, {"id": 2}]})
        abo.zustellen({"status": {"tick": 2}, "ereignisse": [{"id": 3}]})  # nicht abgeholt
        nachricht = await abo.holen()
        assert nachricht["status"]["tick"] == 2  # neuester Zustand …
        assert [e["id"] for e in nachricht["ereignisse"]] == [1, 2, 3]  # … alle Ereignisse
        abo.zustellen({"status": {"tick": 3}, "ereignisse": [{"id": 3}, {"id": 4}]})
        assert [e["id"] for e in (await abo.holen())["ereignisse"]] == [4]  # nichts doppelt

    asyncio.run(ablauf())
