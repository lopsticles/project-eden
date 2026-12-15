"""Phase 10.3: Launcher (Startseite) und Einstellungsdateien."""

import tomllib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from eden import einstellungen
from eden.server import launcher
from eden.server.launcher import ModellWahl, Wahl, aenderungen, erstelle_launcher


def test_toml_schreiben_zusammenfuehren_und_lesen(tmp_path: Path):
    pfad = tmp_path / "config.toml"
    pfad.write_text('[welt]\nname = "Alt"\nbewohner = 20\n\n[ki]\nstandard = "regeln"\n', encoding="utf-8")
    einstellungen.aendern(pfad, {"ki": {"standard": "lokal:qwen3:8b", "warten_s": 300.0, "aus": True},
                                 "anbieter": {"lokal": {"art": "ollama", "adresse": "http://x:1/v1"}},
                                 "welt": {"bewohner": einstellungen.LOESCHEN}})
    daten = tomllib.loads(pfad.read_text(encoding="utf-8"))
    assert daten == {"welt": {"name": "Alt"},
                     "ki": {"standard": "lokal:qwen3:8b", "warten_s": 300.0, "aus": True},
                     "anbieter": {"lokal": {"art": "ollama", "adresse": "http://x:1/v1"}}}
    assert pfad.read_text(encoding="utf-8").startswith("# Geschrieben vom Eden-Launcher")
    einstellungen.aendern(pfad, {"ki": {"text": 'mit "Anführung" und \\ Strich'}})
    assert tomllib.loads(pfad.read_text(encoding="utf-8"))["ki"]["text"] == 'mit "Anführung" und \\ Strich'


def test_adresse_ordnen():
    assert launcher.adresse_ordnen("192.168.1.20:11434") == "http://192.168.1.20:11434/v1"
    assert launcher.adresse_ordnen("http://pc:1234/v1/") == "http://pc:1234/v1"
    assert launcher.adresse_ordnen("https://ki.example") == "https://ki.example/v1"


def test_schluessel_nur_in_der_geheimen_datei():
    wahl = Wahl(welt="neu", haupt=ModellWahl(weg="lokal", modell="qwen3:8b", adresse="pc:11434",
                                            lokal_schluessel="kennwort"),
                rueckfall=ModellWahl(weg="openrouter", modell="qwen/qwen3.7-flash"),
                openrouter_schluessel="sk-or-geheim", monatslimit=5, tage_je_stunde=3)
    allgemein, geheim = aenderungen(wahl, gespeichert_or=False)
    assert allgemein["ki"]["standard"] == "lokal:qwen3:8b"
    assert allgemein["ki"]["rueckfall"] == "openrouter:qwen/qwen3.7-flash"
    assert allgemein["ki"]["max_parallel"] == 3 and allgemein["ki"]["warten_s"] == 300.0
    assert allgemein["anbieter"]["lokal"] == {"art": "ollama", "adresse": "http://pc:11434/v1"}
    assert "geheim" not in str(allgemein) and "kennwort" not in str(allgemein)
    assert geheim == {"anbieter": {"lokal": {"schluessel": "kennwort"},
                                   "openrouter": {"schluessel": "sk-or-geheim"}}}
    ohne = Wahl(welt="neu", haupt=ModellWahl(weg="openrouter", modell="qwen/qwen3.7-flash"))
    with pytest.raises(ValueError, match="Schlüssel"):
        aenderungen(ohne, gespeichert_or=False)
    assert aenderungen(ohne, gespeichert_or=True)[1] == {}  # gespeicherten behalten


def test_lokale_server_werden_gesucht(monkeypatch):
    antworten = {"http://localhost:11434/v1": ["qwen3:8b", "llama3.2"], "http://pc:9/v1": None}
    monkeypatch.setattr(launcher, "modelle_abfragen", lambda a, s="", zeitlimit=2.0: antworten.get(a))
    gefunden = launcher.lokal_suchen(["pc:9"])
    assert [(g["name"], g["erreichbar"], g["modelle"]) for g in gefunden] == [
        ("Ollama", True, ["qwen3:8b", "llama3.2"]), ("LM Studio", False, []), ("Eigene Adresse", False, [])]


def test_welt_anlegen_starten_anhalten_und_fortsetzen():
    with TestClient(erstelle_launcher(".")) as client:
        assert client.get("/", follow_redirects=False).headers["location"] == "start/"
        assert "PROJECT EDEN" in client.get("/start/").text
        z = client.get("/api/start/zustand").json()
        assert z["laeuft"] is None and z["welten"] == [] and z["bisher"]["standard"] == "regeln"

        r = client.post("/api/start/los", json={"welt": "neu", "name": "Mein Dorf", "bewohner": 6,
                                                 "startwert": 321, "haupt": {"weg": "regeln"},
                                                 "tage_je_stunde": 24})
        assert r.status_code == 200, r.text
        status = client.get("/api/status").json()  # jetzt antwortet die Welt
        assert status["name"] == "Mein Dorf" and status["lebend"] == 6 and status["startwert"] == 321
        assert not status["pausiert"] and abs(status["tempo"] - 24 * 24 / 3600) < 1e-9
        assert client.get("/start/").status_code == 200  # die Startseite bleibt erreichbar
        z = client.get("/api/start/zustand").json()
        assert z["laeuft"]["name"] == "Mein Dorf" and z["welten"] == []
        assert client.post("/api/start/los", json={"welt": "neu", "haupt": {"weg": "regeln"}}).status_code == 409

        config = tomllib.loads(Path("config.toml").read_text(encoding="utf-8"))
        assert config["speicher"]["datenbank"] == "data/mein-dorf.db"
        assert config["ki"]["standard"] == "regeln" and config["server"]["tage_je_stunde"] == 24
        assert not Path("config.local.toml").exists()

        assert client.post("/api/start/anhalten").json() == {"weiter": "/start/"}
        assert client.get("/", follow_redirects=False).headers["location"] == "start/"
        (welt,) = client.get("/api/start/zustand").json()["welten"]
        assert welt["name"] == "Mein Dorf" and welt["lebend"] == 6

        r = client.post("/api/start/los", json={"welt": welt["datei"], "haupt": {"weg": "regeln"},
                                                 "tage_je_stunde": 3})
        assert r.status_code == 200, r.text
        assert client.get("/api/status").json()["name"] == "Mein Dorf"
        assert client.post("/api/start/los", json={"welt": "anderswo.db", "haupt": {"weg": "regeln"}}).status_code == 409


def test_unbekannte_welt_und_fehlender_schluessel():
    with TestClient(erstelle_launcher(".")) as client:
        assert client.post("/api/start/los", json={"welt": "/etc/passwd", "haupt": {"weg": "regeln"}}).status_code == 404
        r = client.post("/api/start/los", json={"welt": "neu", "haupt": {"weg": "openrouter", "modell": "x/y"}})
        assert r.status_code == 400 and "Schlüssel" in r.json()["detail"]
        assert client.get("/api/start/zustand").json()["welten"] == []  # nichts angelegt


def test_modell_testen_mit_test_modell(monkeypatch):
    with TestClient(erstelle_launcher(".")) as client:
        r = client.post("/api/start/test", json={"modell": {"weg": "regeln"}}).json()
        assert r["ok"]
        r = client.post("/api/start/test", json={"modell": {"weg": "openrouter", "modell": "qwen/qwen3.7-flash"}}).json()
        assert not r["ok"] and "Schlüssel" in r["meldung"]
        r = client.post("/api/start/test", json={"modell": {"weg": "lokal", "modell": ""}}).json()
        assert not r["ok"] and "Modell" in r["meldung"]


def test_3d_programm_nur_im_paket():
    with TestClient(erstelle_launcher(".")) as client:
        assert client.get("/api/start/zustand").json()["programm_3d"] is False
        assert client.post("/api/start/programm").status_code == 404
    exe = Path("3D-Programm/Eden-3D.exe")
    exe.parent.mkdir()
    exe.write_bytes(b"")
    with TestClient(erstelle_launcher(".")) as client:
        assert client.get("/api/start/zustand").json()["programm_3d"] is True
        assert client.post("/api/start/programm").status_code == 409  # erst eine Welt starten
