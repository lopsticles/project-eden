import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from eden.__main__ import main
from eden.config import DEFAULTS
from eden.server.app import erstelle_app
from eden.server.laufzeit import Laufzeit
from eden.simulation.erschaffung import neue_welt
from eden.simulation.schleife import Simulation
from eden.speicher import laden, speichern
from eden.sperre import Schreibsperre, WeltGesperrt


@pytest.fixture
def db(tmp_path: Path) -> Path:
    pfad = tmp_path / "welt.db"
    speichern(neue_welt(DEFAULTS["welt"]), pfad)
    return pfad


def warte_bis(bedingung, sekunden: float = 10.0) -> None:
    ende = time.monotonic() + sekunden
    while not bedingung():
        assert time.monotonic() < ende, "Zeitüberschreitung"
        time.sleep(0.01)


# --- Sperre --------------------------------------------------------------------------------


def test_sperre_schliesst_zweiten_aus(db: Path):
    with Schreibsperre(db, wer="Test A"), pytest.raises(WeltGesperrt, match="Test A"):
        Schreibsperre(db).erwerben()
    with Schreibsperre(db):  # danach wieder frei
        pass


def test_cli_schreibt_nicht_waehrend_server_laeuft(db: Path, capsys):
    laufzeit = Laufzeit(db, pausiert=True)
    try:
        assert main(["lauf", "--datei", str(db), "--tage", "1"]) == 1
        assert main(["eingriff", "regen", "--datei", str(db)]) == 1
        assert "eden server" in capsys.readouterr().err
        assert main(["status", "--datei", str(db)]) == 0  # lesen geht
    finally:
        laufzeit.beenden()
    assert main(["lauf", "--datei", str(db), "--stunden", "1"]) == 0  # danach wieder frei


def test_neu_ueberschreiben_entfernt_wal_dateien(tmp_path: Path):
    db = str(tmp_path / "w.db")
    main(["neu", "--datei", db])
    main(["lauf", "--datei", db, "--tage", "2"])
    assert main(["neu", "--datei", db, "--startwert", "5", "--ueberschreiben"]) == 0
    welt = laden(db)
    assert welt.startwert == 5 and welt.tick == 0


# --- Laufzeit ------------------------------------------------------------------------------


def test_laufzeit_verlauf_gleich_kommandozeile(db: Path, tmp_path: Path):
    laufzeit = Laufzeit(db, tempo=0)  # so schnell wie möglich
    laufzeit.starten()
    warte_bis(lambda: laufzeit.welt.tick >= 60)
    laufzeit.pausieren()
    ticks = laufzeit.welt.tick
    laufzeit.beenden()

    vergleich = tmp_path / "vergleich.db"
    Simulation(neue_welt(DEFAULTS["welt"])).laufen(ticks, vergleich)
    assert laden(db) == laden(vergleich)


def test_pause_haelt_an(db: Path):
    laufzeit = Laufzeit(db, tempo=0)
    laufzeit.starten()
    try:
        warte_bis(lambda: laufzeit.welt.tick >= 5)
        laufzeit.pausieren()
        stand = laufzeit.welt.tick
        time.sleep(0.2)
        assert laufzeit.welt.tick == stand
        assert laden(db).tick == stand  # beim Pausieren gesichert
        laufzeit.fortsetzen()
        warte_bis(lambda: laufzeit.welt.tick > stand)
    finally:
        laufzeit.beenden()


def test_tempo_wird_eingehalten(db: Path):
    laufzeit = Laufzeit(db, tempo=20)  # 20 Stunden pro Sekunde
    laufzeit.starten()
    time.sleep(1.0)
    laufzeit.pausieren()
    tick = laufzeit.welt.tick
    laufzeit.beenden()
    assert 12 <= tick <= 24


def test_beenden_sichert_und_gibt_frei(db: Path):
    laufzeit = Laufzeit(db, tempo=0)
    laufzeit.starten()
    warte_bis(lambda: laufzeit.welt.tick >= 30)
    laufzeit.beenden()
    laufzeit.beenden()  # zweimal schadet nicht
    assert laden(db).tick == laufzeit.welt.tick
    with Schreibsperre(db):
        pass


def test_negatives_tempo_abgelehnt(db: Path):
    laufzeit = Laufzeit(db, pausiert=True)
    try:
        with pytest.raises(ValueError):
            laufzeit.setze_tempo(-1)
    finally:
        laufzeit.beenden()


# --- API -----------------------------------------------------------------------------------


def test_api_status_und_steuerung(db: Path):
    laufzeit = Laufzeit(db, tempo=0, pausiert=True)
    with TestClient(erstelle_app(laufzeit)) as client:
        status = client.get("/api/status").json()
        assert status["name"] == "Eden" and status["pausiert"] and status["lebend"] == 20
        assert status["zeit"].startswith("Tag 1 · Frühling · Jahr 1")

        assert client.post("/api/steuerung", json={"aktion": "weiter"}).json()["pausiert"] is False
        warte_bis(lambda: client.get("/api/status").json()["tick"] > 10)
        assert client.post("/api/steuerung", json={"aktion": "pause"}).json()["pausiert"]

        neu = client.post("/api/steuerung", json={"aktion": "tempo", "tempo": 10}).json()
        assert neu["tempo"] == 10
        assert client.post("/api/steuerung", json={"aktion": "tempo"}).status_code == 422
        assert client.post("/api/steuerung", json={"aktion": "tempo", "tempo": -2}).status_code == 422
        assert client.post("/api/steuerung", json={"aktion": "explodieren"}).status_code == 422
        assert client.get("/docs").status_code == 200  # automatische API-Doku
    # Nach dem Herunterfahren: gesichert und freigegeben
    with Schreibsperre(db):
        pass
