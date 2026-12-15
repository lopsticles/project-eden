import json
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from eden.config import DEFAULTS
from eden.gateway.anbieter import Anfrage
from eden.gateway.gateway import Gateway
from eden.server.app import SCHLUESSEL_HEADER, erstelle_app
from eden.server.laufzeit import TEMPI, Laufzeit
from eden.simulation import gedaechtnis
from eden.simulation.erschaffung import neue_welt
from eden.simulation.modell import Erinnerung
from eden.speicher import laden, speichern

BERTA, ALRIK = 6, 17


def config(standard="regeln"):
    return {**DEFAULTS, "ki": {**DEFAULTS["ki"], "standard": standard}, "anbieter": {}}


@pytest.fixture
def pfad(tmp_path: Path) -> Path:
    p = tmp_path / "welt.db"
    w = neue_welt(DEFAULTS["welt"])
    b = w.bewohner[BERTA]
    b.plan = {"tag": 0, "arbeit": "holzen", "essen": "sparsam", "treffen": ALRIK,
              "gedanke": "Holz für den Winter.", "ziel": "Ein warmes Haus."}
    b.beziehungen = {str(ALRIK): {"zuneigung": -0.3, "vertrauen": 0.2, "notiz": "Laut.", "gespraeche": 2}}
    gedaechtnis.merken(w, b, Erinnerung(tick=0, art="rueckblick", text="Rückblick: Ein guter Tag.", wichtigkeit=6))
    speichern(w, p)
    return p


def client(laufzeit: Laufzeit, **optionen) -> TestClient:
    return TestClient(erstelle_app(laufzeit, **optionen))


def test_profil_zeigt_denken(pfad: Path):
    with client(Laufzeit(pfad, pausiert=True)) as c:
        p = c.get(f"/api/bewohner/{BERTA}").json()
        assert p["gedanke"] == "Holz für den Winter." and p["ziel_text"] == "Ein warmes Haus."
        assert p["plan"] == {"vorhaben": "", "tun": None, "arbeit": "holzen", "wo": None, "von": None,
                             "bis": None, "abgelehnt": "", "austausch": None, "austausch_stand": None,
                             "ertrag": "lager", "essen": "sparsam", "treffen": "Alrik",
                             "getroffen": False, "gedanke": "Holz für den Winter.", "lehren": None}  # Plan von vor 6.1
        (r,) = p["beziehungen"]
        assert r["name"] == "Alrik" and r["zuneigung"] == -0.3 and "magst ihn eher nicht" in r["text"]
        assert p["rueckblicke"][0]["text"] == "Ein guter Tag."
        assert p["ki"] == {"modell": None, "wirksam": "regeln", "anfragen": 0, "kosten": 0.0}
        ohne = c.get("/api/bewohner/1").json()
        assert ohne["plan"] is None and ohne["beziehungen"] == [] and ohne["gedanke"] == ""
        assert c.get("/api/bewohner").json()[BERTA - 1]["gedanke"] == "Holz für den Winter."


def test_ki_status_und_kosten(pfad: Path):
    # Zwei Anfragen im Protokoll, als hätten Bewohner sie gestellt
    gateway = Gateway(config("test"), protokoll=pfad)
    for zweck in ("tagesplan", "rueckblick"):
        gateway.fragen(Anfrage(zweck=zweck, bewohner=BERTA, tick=0,
                               nachrichten=[{"role": "user", "content": "?"}]), "test")
    gateway.schliessen()
    with client(Laufzeit(pfad, pausiert=True, tempo=TEMPI[0], config=config())) as c:
        k = c.get("/api/ki").json()
        assert k["aktiv"] is False and k["standard"] == "regeln" and k["budget"] == 5.0
        assert k["gesamt"]["anfragen"] == 2 and k["letzte_echte_stunde"]["anfragen"] == 2
        assert set(k["zwecke"]) == {"tagesplan", "rueckblick"}
        assert k["je_echte_stunde"] is None  # pausiert
        assert k["modelle"] == {"regeln": 20}
        namen = k["modell_bewohner"]["regeln"]
        assert len(namen) == 20 and namen == sorted(namen)
        assert c.get(f"/api/bewohner/{BERTA}").json()["ki"]["anfragen"] == 2


def test_je_echte_stunde_hochgerechnet(pfad: Path):
    laufzeit = Laufzeit(pfad, pausiert=True, tempo=24 / 3600, config=config())
    with client(laufzeit) as c:
        laufzeit.mit_welt(lambda w: setattr(w, "tick", 48))
        with sqlite3.connect(pfad) as db:  # 0,02 $ an Tag 1 und 2 → 0,01 $ je Tag
            db.execute(
                "INSERT INTO ki_anfragen (tick, zweck, modell, tokens_ein, tokens_aus, kosten, dauer, "
                "erfolg, anfrage, zeitpunkt) VALUES (5, 'tagesplan', 'x', 0, 0, 0.02, 0, 1, x'', '')")
        laufzeit._pausiert = False  # ohne den Hintergrund-Thread: nur der Zustand zählt
        k = c.get("/api/ki").json()
        assert k["tage"] == 2 and k["je_simtag"] == pytest.approx(0.01)
        assert k["je_echte_stunde"] == pytest.approx(0.01)  # 1 Tag je Stunde
        laufzeit._pausiert = True


def test_modell_waehlen_schaltet_ki_zu(pfad: Path):
    laufzeit = Laufzeit(pfad, pausiert=True, config=config())
    with client(laufzeit) as c:
        assert laufzeit.gateway is None
        falsch = c.post(f"/api/bewohner/{BERTA}/modell", json={"modell": "gibtsnicht:x"})
        assert falsch.status_code == 400 and "Unbekannter Anbieter" in falsch.json()["detail"]
        assert laufzeit.gateway is None and laufzeit.welt.bewohner[BERTA].modell is None
        ok = c.post(f"/api/bewohner/{BERTA}/modell", json={"modell": "test"}).json()
        assert ok["modell"] == "test" and ok["wirksam"] == "test"
        assert laufzeit.gateway is not None and c.get("/api/ki").json()["aktiv"] is True
        # Ab jetzt denkt Berta: um 5 Uhr kommt ihr Tagesplan
        laufzeit.mit_welt(lambda w: [laufzeit.simulation.tick() for _ in range(6)])
        laufzeit.gateway._pool.shutdown(wait=True)
        laufzeit.mit_welt(lambda w: laufzeit.simulation.tick())
        assert c.get("/api/ki").json()["gesamt"]["anfragen"] == 1
        zurueck = c.post(f"/api/bewohner/{BERTA}/modell", json={"modell": ""}).json()
        assert zurueck == {"modell": None, "wirksam": "regeln", "anfragen": 1, "kosten": 0.0}
        assert c.post("/api/bewohner/999/modell", json={"modell": None}).status_code == 404
    assert laden(pfad).bewohner[BERTA].modell is None  # gespeichert


def test_modell_waehlen_braucht_schluessel(pfad: Path):
    with client(Laufzeit(pfad, pausiert=True, config=config()), schluessel="s") as c:
        assert c.post(f"/api/bewohner/{BERTA}/modell", json={"modell": "test"}).status_code == 401
        assert c.post(f"/api/bewohner/{BERTA}/modell", json={"modell": "test"},
                      headers={SCHLUESSEL_HEADER: "s"}).status_code == 200


def test_langsame_tempostufen(pfad: Path):
    assert TEMPI[0] == pytest.approx(24 / 3600) and TEMPI[0] < TEMPI[1] < TEMPI[2] < 0.5
    with client(Laufzeit(pfad, pausiert=True)) as c:
        s = c.post("/api/steuerung", json={"aktion": "tempo", "tempo": TEMPI[0]}).json()
        assert s["tempo"] == TEMPI[0] and s["tempi"][0] == TEMPI[0]
        assert json.loads(json.dumps(s["tempi"])) == list(TEMPI)  # genau zurück (für indexOf im Browser)


def test_budget_einstellbar_und_gemerkt(pfad: Path):
    """2D-Ansicht: Budget gesamt und je Monat ändern – gilt sofort, bleibt nach Neustart."""
    cfg = config("test")
    cfg["ki"] = {**cfg["ki"], "budget_usd": 5.0, "budget_monat_usd": 10.0}
    laufzeit = Laufzeit(pfad, pausiert=True, config=cfg)
    with client(laufzeit) as c:
        k = c.post("/api/ki/budget", json={"budget_usd": 50, "budget_monat_usd": 25}).json()
        assert k["budget"] == 50 and k["budget_monat"] == 25
        assert laufzeit.gateway.budget == 50 and laufzeit.gateway.budget_monat == 25
        k = c.post("/api/ki/budget", json={"budget_monat_usd": 0}).json()  # 0 = kein Monatslimit
        assert k["budget"] == 50 and k["budget_monat"] is None and laufzeit.gateway.budget_monat is None
        assert c.post("/api/ki/budget", json={"budget_usd": -1}).status_code == 422
    assert cfg["ki"]["budget_usd"] == 5.0  # übergebene config unverändert
    with client(Laufzeit(pfad, pausiert=True, config=cfg)) as c:  # Neustart: gemerkt
        k = c.get("/api/ki").json()
        assert k["budget"] == 50 and k["budget_monat"] is None


def test_budget_braucht_schluessel(pfad: Path):
    with client(Laufzeit(pfad, pausiert=True, config=config("test")), schluessel="geheim") as c:
        assert c.post("/api/ki/budget", json={"budget_usd": 50}).status_code == 401
        assert c.post("/api/ki/budget", json={"budget_usd": 50},
                      headers={SCHLUESSEL_HEADER: "geheim"}).status_code == 200
