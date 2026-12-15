"""Abnahme Phase 3: Alles im Browser beobachtbar und steuerbar.

Ein echter Browser (Chromium über Playwright) spielt den ganzen Ablauf durch – gegen einen
echten Server mit Zugangsschlüssel. Jede Aktion im Browser wird an der Welt selbst geprüft.

Läuft nur, wenn Playwright samt Browser installiert ist:
    pip install -e ".[dev,server,browser]" && playwright install chromium
Sonst (z. B. auf GitHub) wird der Test übersprungen.
"""

import socket
import threading
import time

import pytest

sync_api = pytest.importorskip("playwright.sync_api")
uvicorn = pytest.importorskip("uvicorn")

from eden.config import DEFAULTS
from eden.server.app import erstelle_app
from eden.server.laufzeit import Laufzeit
from eden.simulation.erschaffung import neue_welt
from eden.simulation.schleife import Simulation

SCHLUESSEL = "abnahme-42"


def freier_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    pfad = tmp_path_factory.mktemp("abnahme") / "welt.db"
    Simulation(neue_welt(DEFAULTS["welt"])).laufen(100 * 24 + 12, pfad)  # Sommer, mittags
    laufzeit = Laufzeit(pfad, tempo=5, pausiert=True)
    # Schlüssel auch lokal verlangen – so verhält sich der Browser wie ein Gerät im Heimnetz.
    app = erstelle_app(laufzeit, schluessel=SCHLUESSEL, lokal_vertrauen=False)
    port = freier_port()
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    faden = threading.Thread(target=srv.run, daemon=True)
    faden.start()
    ende = time.monotonic() + 15
    while not srv.started:
        assert time.monotonic() < ende, "Server startet nicht"
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}/", laufzeit
    srv.should_exit = True
    faden.join(timeout=15)


@pytest.fixture(scope="module")
def seite(server):
    url, _ = server
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except sync_api.Error as fehler:  # Browser nicht installiert
            pytest.skip(f"Kein Browser verfügbar: {fehler}")
        seite = browser.new_page(viewport={"width": 1500, "height": 950})
        fehler: list[str] = []
        seite.on("pageerror", lambda e: fehler.append(str(e)))
        seite.goto(url + "2d")
        seite.wait_for_selector("#verbindung.verbunden", timeout=10000)
        seite.fehler = fehler
        yield seite
        browser.close()


def welt(server):
    _, laufzeit = server
    return laufzeit.mit_welt(lambda w: w)


def warte(bedingung, sekunden=10.0):
    ende = time.monotonic() + sekunden
    while not bedingung():
        assert time.monotonic() < ende, "Zeitüberschreitung"
        time.sleep(0.05)


# --- Beobachten ----------------------------------------------------------------------------


def test_beobachten_karte_und_leiste(seite):
    assert "Sommer" in seite.locator("#datum").inner_text()
    assert seite.locator("#bevoelkerung").inner_text() == "20"
    assert seite.locator("#schloss").inner_text() == "🔒"  # zuschauen ohne Schlüssel
    # Die Karte ist wirklich gezeichnet (nicht leer)
    farbig = seite.evaluate("""() => {
        const c = document.getElementById('karte'), g = c.getContext('2d');
        const d = g.getImageData(c.width / 2 - 20, c.height / 2 - 20, 40, 40).data;
        let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] + d[i+1] + d[i+2] > 60) n++;
        return n; }""")
    assert farbig > 1000


def test_beobachten_bewohner_und_profil(seite):
    assert seite.locator("#bewohnerliste li").count() == 20
    seite.locator("#bewohnerliste li").first.click()
    seite.wait_for_selector("#profil-ansicht:not([hidden])")
    warte(lambda: seite.locator("#profil-persoenlichkeit .bedarf").count() == 4)
    assert seite.locator("#profil-name").inner_text()
    assert seite.locator("#profil-ereignisse li").count() >= 1
    seite.click("#zurueck")
    seite.wait_for_selector("#liste-ansicht:not([hidden])")


def test_beobachten_protokoll_und_statistik(seite):
    assert seite.locator("#ereignisse li").count() >= 10
    seite.select_option("#filter", "Kalender")
    warte(lambda: all("beginnt" in t or "entsteht" in t
                      for t in seite.locator("#ereignisse li").all_inner_texts()))
    seite.select_option("#filter", "Alle")
    seite.click("#reiter-statistik")
    # „attached“: eine waagerechte Linie (Bevölkerung konstant 20) hat keine Höhe und gilt
    # für Playwright nicht als „sichtbar“
    seite.wait_for_selector(".diagramm path.reihe", state="attached")
    assert seite.locator(".diagramm").count() == 10  # seit 6.4 Zusammenleben, Habe, Regeln; seit 8.6 Familien, Alter
    assert "Tage" in seite.locator("#statistik-hinweis").inner_text()
    seite.click("#reiter-ereignisse")


# --- Steuern -------------------------------------------------------------------------------


def test_steuern_mit_schluessel(seite, server):
    _, laufzeit = server
    assert laufzeit.pausiert
    seite.click("#knopf-lauf")  # ohne Schlüssel → Abfrage
    seite.wait_for_selector("#schluessel-dialog[open]")
    seite.fill("#schluessel-eingabe", "falsch")
    seite.click("#schluessel-dialog button[value=ok]")
    warte(lambda: seite.locator("#schluessel-fehler").is_visible())
    seite.fill("#schluessel-eingabe", SCHLUESSEL)
    seite.click("#schluessel-dialog button[value=ok]")
    warte(lambda: not laufzeit.pausiert)
    assert seite.locator("#schloss").inner_text() == "🔓"
    tick = welt(server).tick
    warte(lambda: welt(server).tick > tick)  # die Zeit läuft

    seite.click("#schneller")
    warte(lambda: laufzeit.tempo == 10)
    seite.keyboard.press("Space")
    warte(lambda: laufzeit.pausiert)
    # Ein Live-Takt von kurz vor der Pause kann noch eintreffen; der nächste zeigt „pausiert“.
    warte(lambda: "pausiert" in seite.locator("#laufstatus").inner_text())


def test_eingreifen(seite, server):
    def eingriff(art, **felder):
        seite.click(f".eingriff[data-art={art}]")
        seite.wait_for_selector("#eingriff-dialog[open]")
        for name, wert in felder.items():
            seite.locator(f"#eingriff-dialog [name={name}]").fill(str(wert))
        seite.click("#eingriff-ausfuehren")
        warte(lambda: not seite.locator("#eingriff-dialog").is_visible())

    eingriff("duerre", tage=30, staerke=0.5)
    warte(lambda: "duerre" in welt(server).lage)
    assert welt(server).lage["duerre"]["staerke"] == 0.5
    warte(lambda: "Dürre" in seite.locator("#lage").inner_text())

    eingriff("regen")
    warte(lambda: "duerre" not in welt(server).lage)

    eingriff("seuche", anteil=0.25)
    warte(lambda: sum(b.krankheit > 0 for b in welt(server).bewohner.values()) >= 5)

    lager = next(o for o in welt(server).orte.values() if o.art == "lager")
    vorher = lager.vorrat["nahrung"]
    eingriff("vorrat", nahrung=500)
    warte(lambda: lager.vorrat["nahrung"] == vorher + 500)

    warte(lambda: seite.locator("#ereignisse li.art-eingriff").count() >= 4)


def test_keine_fehler_im_browser(seite):
    assert seite.fehler == []
