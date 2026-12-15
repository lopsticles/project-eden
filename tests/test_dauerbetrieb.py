"""Phase 9.2: Dauerbetrieb – Tempo und Pause überstehen einen Neustart, Sicherung."""

import os
import sqlite3
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from eden.config import DEFAULTS
from eden.server.laufzeit import STANDARD_TEMPO, Laufzeit, tempo_aus_tagen
from eden.simulation.erschaffung import neue_welt
from eden.speicher import SpeicherFehler, laden, sichern, speichern


@pytest.fixture
def pfad(tmp_path: Path) -> Path:
    p = tmp_path / "eden.db"
    speichern(neue_welt(DEFAULTS["welt"]), p)
    return p


def starten(pfad, **kw):
    lz = Laufzeit(pfad, **kw)
    lz.sperre.freigeben()  # nur Einstellungen prüfen, nicht laufen lassen
    return lz


def test_ohne_angabe_sicherer_standard_oder_config(pfad):
    assert starten(pfad, tempo=None, pausiert=None).tempo == STANDARD_TEMPO == tempo_aus_tagen(1)
    lz = starten(pfad, tempo=None, pausiert=None, config={**DEFAULTS, "server": {"tage_je_stunde": 6}})
    assert lz.tempo == pytest.approx(6 * 24 / 3600) and not lz.pausiert


def test_tempo_und_pause_werden_gemerkt(pfad):
    lz = starten(pfad, tempo=None, pausiert=None)
    lz.setze_tempo(0.5)
    lz.pausieren()
    lz2 = starten(pfad, tempo=None, pausiert=None, config={**DEFAULTS, "server": {"tage_je_stunde": 6}})
    assert lz2.tempo == 0.5 and lz2.pausiert  # gemerkt geht vor der Einstellung
    lz2.fortsetzen()
    assert not starten(pfad, tempo=None, pausiert=None).pausiert
    assert starten(pfad, tempo=2.0, pausiert=True).tempo == 2.0  # ausdrücklich angegeben geht vor


def test_sichern_auch_bei_offener_verbindung_und_behalten(pfad, tmp_path):
    offen = sqlite3.connect(pfad)  # wie ein laufender Server
    ordner = tmp_path / "sicherung"
    ziele = []
    for i in range(4):
        ziel = sichern(pfad, ordner, behalten=2)
        neu = ziel.with_name(f"eden-2026-01-0{i + 1}-0000.db")  # verschiedene Zeitpunkte
        ziel.replace(neu)
        ziele.append(neu)
        time.sleep(0.01)
    offen.close()
    sichern(pfad, ordner, behalten=2)
    bleiben = sorted(ordner.glob("eden-*.db"))
    assert len(bleiben) == 2 and ziele[0] not in bleiben
    assert laden(bleiben[-1]).startwert == laden(pfad).startwert
    assert not list(ordner.glob("*.teil"))
    with pytest.raises(SpeicherFehler):
        sichern(tmp_path / "gibtsnicht.db", ordner)
    assert os.access(bleiben[-1], os.R_OK)


def test_bericht_ueber_den_dauerbetrieb(pfad):
    from eden import bericht
    from eden.ki_einrichtung import einrichten
    from eden.simulation.schleife import Simulation

    config = {**DEFAULTS, "ki": {**DEFAULTS["ki"], "standard": "teuer", "budget_monat_usd": 0.5},
              "anbieter": {"teuer": {"art": "test", "preis_ein": 100, "preis_aus": 100}}}
    w = laden(pfad)
    systeme, gateway, d = einrichten(w, config, pfad)
    Simulation(w, systeme).laufen(30, pfad)
    d.abschliessen(w)
    speichern(w, pfad)
    gateway.schliessen()
    sichern(pfad, pfad.parent / "sicherung")
    b = bericht.erstellen(pfad, tage=1)
    assert b["starts"] == 1 and b["anfragen"] > 0 and 0 < b["kosten"] <= 0.5
    assert b["fehler"].get("Monatslimit erreicht", 0) > 0 and b["budget_monat"] == 0.5
    assert b["sicherungen_anzahl"] == 1 and b["lebend"] == 20
    text = bericht.als_text(b)
    assert "Monatslimit erreicht" in text and "Limit 0.50 $" in text and "Sicherungen: 1" in text
    leer = bericht.erstellen(pfad, tage=1, jetzt=datetime.now(UTC) + timedelta(days=30))
    assert leer["anfragen"] == 0 and leer["starts"] == 0


def test_fehlerarten_im_bericht():
    from eden import bericht

    assert bericht._fehlerart('HTTP 403: {"error":{"message":"Key limit exceeded (total limit)."}}') \
        == bericht.SCHLUESSEL_LIMIT
    assert bericht._fehlerart("Stundengrenze fürs Claude-Abo erreicht (30 Anfragen) – wieder frei in etwa 3 min.") \
        == bericht._fehlerart("Stundengrenze fürs Claude-Abo erreicht (30 Anfragen) – wieder frei in etwa 1 min.")


def test_welt_haelt_bei_limit_an_und_laesst_sich_fortsetzen(pfad):
    from eden.speicher import einstellung_lesen

    config = {**DEFAULTS, "ki": {**DEFAULTS["ki"], "standard": "teuer", "budget_usd": 0.5, "warten_s": 1},
              "anbieter": {"teuer": {"art": "test", "preis_ein": 1000, "preis_aus": 1000}}}
    lz = Laufzeit(pfad, tempo=0.0, pausiert=False, config=config)
    lz.starten()
    try:
        ende = time.monotonic() + 30
        while not lz.pausiert and time.monotonic() < ende:
            time.sleep(0.05)
        assert lz.pausiert and lz.fehler is None
        assert "Budget erschöpft" in lz.pause_grund
        assert einstellung_lesen(pfad, "server_pause_grund") == lz.pause_grund
        tick = lz.welt.tick
        time.sleep(0.3)
        assert lz.welt.tick == tick  # steht wirklich
        lz.budget_setzen(gesamt=1000.0)
        lz.fortsetzen()
        assert lz.pause_grund is None and lz.gateway.stopp_grund is None
        assert einstellung_lesen(pfad, "server_pause_grund") == ""
        ende = time.monotonic() + 10
        while lz.welt.tick == tick and time.monotonic() < ende:
            time.sleep(0.05)
        assert lz.welt.tick > tick  # läuft wieder
    finally:
        lz.beenden()
