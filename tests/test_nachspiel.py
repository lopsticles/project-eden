import json
import random
import sqlite3
import time
from pathlib import Path

import pytest

from eden.__main__ import main
from eden.config import DEFAULTS
from eden.gateway.anbieter import Anfrage, TestModell
from eden.gateway.gateway import Gateway
from eden.ki_einrichtung import einrichten
from eden.nachspiel import nachspielen
from eden.server.laufzeit import Laufzeit
from eden.simulation import eingriffe
from eden.simulation.erschaffung import neue_welt
from eden.simulation.schleife import Simulation
from eden.speicher import ki_laeufe_lesen, laden, speichern

TAG = 24
BERTA = 6
CEDRIC, AGNES, OTTILIE = 1, 3, 4
ECHTES_INIT = Gateway.__init__  # vor jedem Patchen festhalten


def antwort(a):
    """Antwortet passend zum Zweck – nach zufälliger Bedenkzeit (wie ein echtes Netz)."""
    time.sleep(random.uniform(0, 0.004))
    text = a.nachrichten[-1]["content"]
    if a.zweck == "tagesplan":
        plan = {"tun": random.choice(["holzen", "sammeln", "nichts", "umherstreifen", "gehen"]),
                "wo": "Brunnen", "von": random.choice([None, 8]), "bis": 15,
                "essen": "normal", "wen": None, "gedanke": "Ein Tag wie jeder.",
                "vorhaben": "Weitermachen.", "ziel": "Gut über den Winter kommen.",
                "ertrag": random.choice(["lager", "behalten"]),
                "austausch": random.choice([
                    None, {"art": "nehmen", "ware": "nahrung", "menge": 3},
                    {"art": "geben", "ware": "holz", "menge": 1, "wen": "Alrik"},
                    {"art": "nehmen", "ware": "holz", "menge": 1, "wen": "Berta", "heimlich": True},
                    {"art": "tauschen", "ware": "nahrung", "menge": 1, "wen": "Cedric",
                     "will_ware": "holz", "will_menge": 1}]),
                "teilnehmen": random.random() < 0.7,
                "versammlung": {"anliegen": "Das Lager", "ort": "Lagerfeuer", "stunde": 21 - a.tick % 24 // 2}
                if random.random() < 0.15 else None}
        # Damit jede Anfrageart sicher vorkommt (sonst wackelt der Test): Ottilie nimmt Nahrung aus
        # dem Lager, solange sie keine hat, und bietet Cedric sonst einen Tausch an; Agnes ruft
        # jeden Tag eine Versammlung ein
        if a.bewohner == OTTILIE and "Deine Habe: nichts" in text:
            plan["austausch"] = {"art": "nehmen", "ware": "nahrung", "menge": 10}
        elif a.bewohner == OTTILIE:
            plan["austausch"] = {"art": "tauschen", "ware": "nahrung", "menge": 1, "wen": "Cedric",
                                 "will_ware": "holz", "will_menge": 1}
        if a.bewohner == CEDRIC:  # bleibt, wo er ist – so findet Ottilie ihn sicher
            plan.update(tun="nichts", austausch=None, teilnehmen=False, versammlung=None)
        if a.bewohner == AGNES:
            plan["versammlung"] = {"anliegen": "Das Lager", "ort": "Lagerfeuer", "stunde": 12}
        return json.dumps(plan, ensure_ascii=False)
    if a.zweck == "versammlung":
        if '"stimme"' in text:
            return json.dumps({"stimme": random.choice(["ja", "ja", "nein"])})
        if '"vorschlag"' in text:
            return json.dumps({"sagen": "Hört her.", "vorschlag": random.choice([None, "Teilen.", "Nicht teilen."]),
                               "aufheben": random.choice([None, 1])}, ensure_ascii=False)
        return json.dumps({"sagen": "Ja."})
    if a.zweck == "tausch":
        return json.dumps({"annehmen": random.random() < 0.5, "sagen": "Hm."})
    if a.zweck == "anlass":
        return json.dumps({"gedanke": "Oh.", "tun": random.choice([None, "ausruhen", "umherstreifen"]),
                           "bis": 18}, ensure_ascii=False)
    if a.zweck == "rueckblick":
        return json.dumps({"rueckblick": "Es war ein Tag.", "wichtigkeit": random.randint(2, 8),
                           "neues_ziel": None, "meinungen": []}, ensure_ascii=False)
    if '"sagen"' in text:
        return json.dumps({"sagen": "Na, wie geht's?"}, ensure_ascii=False)
    if '"antwort"' in text:
        return json.dumps({"antwort": "Gut.", "eindruck": random.choice(["freundlich", "neutral"]),
                           "vertrauen": "mehr", "merken": "Nett."}, ensure_ascii=False)
    return json.dumps({"eindruck": "neutral", "vertrauen": "gleich", "merken": ""}, ensure_ascii=False)


def config():
    return {**DEFAULTS, "ki": {**DEFAULTS["ki"], "standard": "test", "warten_s": 0.002,
                               "gespraeche_pro_tag": 2}, "anbieter": {"test": {"art": "test"}}}


@pytest.fixture(autouse=True)
def test_modell(monkeypatch):
    """Jedes Gateway bekommt das zufällig langsame Test-Modell."""
    mit_modell(monkeypatch, antwort)


def mit_modell(monkeypatch, antworten) -> None:
    def init(self, config, protokoll=None, preise=None, anbieter=None):
        ECHTES_INIT(self, config, protokoll, preise, {"test": TestModell(antworten=antworten)})
    monkeypatch.setattr(Gateway, "__init__", init)


def abschnitt(pfad: Path, stunden: int) -> None:
    """Wie `eden lauf`: einrichten, laufen, abschließen, sichern."""
    welt = laden(pfad)
    systeme, gateway, denken = einrichten(welt, config(), pfad)
    Simulation(welt, systeme).laufen(stunden, pfad)
    denken.abschliessen(welt)
    speichern(welt, pfad)
    gateway.schliessen()


def anfragen(pfad: Path) -> list[tuple]:
    with sqlite3.connect(pfad) as db:
        return db.execute("SELECT zweck, bewohner, tick, nr, genutzt FROM ki_anfragen "
                          "ORDER BY tick, zweck, bewohner, nr").fetchall()


def test_lauf_wird_exakt_nachgespielt(tmp_path: Path):
    quelle, kopie = tmp_path / "welt.db", tmp_path / "kopie.db"
    speichern(neue_welt(DEFAULTS["welt"]), quelle)
    abschnitt(quelle, 22)  # endet um 22 Uhr: Rückblicke stehen aus → „zwischen zwei Ticks“
    welt = laden(quelle)
    eingriffe.duerre(welt, 5, 0.6)  # wie `eden eingriff duerre` zwischen zwei Läufen
    speichern(welt, quelle)
    abschnitt(quelle, 31)
    laufzeit = Laufzeit(quelle, pausiert=True, config=config())  # Server: Modellwechsel
    laufzeit.modell_setzen(BERTA, "regeln")
    laufzeit.mit_welt(lambda w: [laufzeit.simulation.tick() for _ in range(5)])
    laufzeit.mit_welt(lambda w: eingriffe.vorrat(w, nahrung=50))  # Eingriff im Betrieb → Anlässe
    laufzeit.mit_welt(lambda w: [laufzeit.simulation.tick() for _ in range(8)])
    laufzeit.beenden()
    abschnitt(quelle, 20)

    original = anfragen(quelle)
    # Tausch und Versammlung kommen hier nur manchmal zustande (zufällige Zeiten) – sicher geprüft in
    # test_tausch_und_versammlung_werden_nachgespielt
    assert {"tagesplan", "rueckblick", "gespraech", "anlass"} <= {a[0] for a in original}
    assert any(a[4] is not None and a[4] % 1 for a in original)  # beim Beenden genutzt
    assert len(ki_laeufe_lesen(quelle)) == 4

    bericht = nachspielen(quelle, kopie)
    assert bericht.abweichungen == 0  # fehlend: beim Beenden abgebrochen, auch im Original ohne Antwort
    assert bericht.unterschiede == [] and bericht.identisch
    assert bericht.antworten == sum(a[4] is not None for a in original)
    assert anfragen(kopie) == [a for a in original if a[4] is not None]
    with sqlite3.connect(kopie) as db:
        assert db.execute("SELECT SUM(kosten) FROM ki_anfragen").fetchone()[0] == 0
    assert laden(kopie).bewohner[BERTA].modell == "regeln"

    # Die Kopie lässt sich wieder nachspielen …
    assert nachspielen(kopie, tmp_path / "kopie2.db").identisch
    # … und bis zu einem früheren Zeitpunkt (ohne Vergleich)
    halb = nachspielen(quelle, tmp_path / "halb.db", bis=2 * TAG)
    assert halb.ticks == 2 * TAG and not halb.verglichen and halb.abweichungen == 0


def test_abweichung_wird_erkannt(tmp_path: Path):
    quelle, kopie = tmp_path / "welt.db", tmp_path / "kopie.db"
    speichern(neue_welt(DEFAULTS["welt"]), quelle)
    abschnitt(quelle, TAG)
    with sqlite3.connect(quelle) as db:  # ein Tagesplan sei im Original anders gefragt worden
        db.execute("UPDATE ki_anfragen SET anfrage = ? WHERE zweck = 'tagesplan' AND bewohner = 1",
                   (__import__("zlib").compress(b'[{"role": "user", "content": "anders"}]'),))
    bericht = nachspielen(quelle, kopie)
    assert bericht.abweichungen == 1 and bericht.identisch  # Antwort trotzdem genutzt


def test_genutzt_wird_protokolliert(tmp_path: Path):
    pfad = tmp_path / "welt.db"
    speichern(neue_welt(DEFAULTS["welt"]), pfad)
    gateway = Gateway(config(), protokoll=pfad)
    gateway.uhr = lambda: 7
    zukunft = [gateway.einreichen(Anfrage(zweck="test", bewohner=1, tick=7, nachrichten=[{"role": "user", "content": "?"}]))
               for _ in range(2)]
    gateway.warten(zukunft, 5)
    zukunft[1].result()
    gateway.zwischen = True
    zukunft[0].result()
    gateway.schliessen()
    assert sorted(anfragen(pfad)) == [("test", 1, 7, 0, 6.5), ("test", 1, 7, 1, 7.0)]


def test_befehl_nachspielen(tmp_path: Path, capsys):
    quelle, kopie = tmp_path / "welt.db", tmp_path / "kopie.db"
    speichern(neue_welt(DEFAULTS["welt"]), quelle)
    abschnitt(quelle, 30)
    assert main(["nachspielen", "--datei", str(quelle), "--ziel", str(kopie)]) == 0
    assert "identisch" in capsys.readouterr().out
    assert main(["nachspielen", "--datei", str(quelle), "--ziel", str(kopie)]) == 1  # schon da
    assert main(["nachspielen", "--datei", str(quelle), "--ziel", str(quelle)]) == 1
    assert main(["nachspielen", "--datei", str(quelle), "--ziel", str(kopie),
                 "--ueberschreiben", "--bis-tag", "1"]) == 0
    assert laden(kopie).tick == TAG


def feste_antwort(a):
    """Ohne Zufall und ohne Bedenkzeit: Ottilie nimmt Holz und bietet Cedric dann einen Tausch an,
    Agnes ruft jeden Tag um 12 Uhr eine Versammlung ein, alle gehen hin und stimmen zu."""
    text = a.nachrichten[-1]["content"]
    if a.zweck == "tagesplan":
        plan = {"tun": "nichts", "essen": "normal", "teilnehmen": True}
        if a.bewohner == OTTILIE:
            plan["austausch"] = ({"art": "nehmen", "ware": "holz", "menge": 10} if "Deine Habe: nichts" in text
                                 else {"art": "tauschen", "ware": "holz", "menge": 1, "wen": "Cedric",
                                       "will_ware": "nahrung", "will_menge": 1})
            plan["teilnehmen"] = False
        if a.bewohner == CEDRIC:
            plan["teilnehmen"] = False
        if a.bewohner == AGNES:
            plan["versammlung"] = {"anliegen": "Das Lager", "ort": "Lagerfeuer", "stunde": 12}
        return json.dumps(plan, ensure_ascii=False)
    if a.zweck == "versammlung":
        if '"stimme"' in text:
            return json.dumps({"stimme": "ja"})
        return json.dumps({"sagen": "Hört her.", "vorschlag": "Wer nimmt, sagt es.", "aufheben": None},
                          ensure_ascii=False)
    if a.zweck == "tausch":
        return json.dumps({"annehmen": True, "sagen": "Gut."})
    return antwort(a)  # Gespräch, Rückblick, Anlass: wie oben (Inhalt zufällig, Zeit egal)


def test_tausch_und_versammlung_werden_nachgespielt(tmp_path: Path, monkeypatch):
    mit_modell(monkeypatch, feste_antwort)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    quelle = tmp_path / "welt.db"
    speichern(neue_welt(DEFAULTS["welt"]), quelle)
    welt = laden(quelle)
    systeme, gateway, denken = einrichten(welt, {**config(), "ki": {**config()["ki"], "warten_s": 5}}, quelle)
    Simulation(welt, systeme).laufen(3 * TAG, quelle)
    denken.abschliessen(welt)
    speichern(welt, quelle)
    gateway.schliessen()
    zwecke = {a[0] for a in anfragen(quelle)}
    assert {"tausch", "versammlung"} <= zwecke
    with sqlite3.connect(quelle) as db:
        arten = {z[0] for z in db.execute("SELECT art FROM ereignisse")}
    assert {"tausch", "versammlung", "regel"} <= arten
    with sqlite3.connect(quelle) as db:  # wirklich das feste Modell, nicht das zufällige
        assert db.execute("SELECT count(*) FROM ereignisse WHERE art='regel' AND text LIKE '%Wer nimmt%'").fetchone()[0]
    assert nachspielen(quelle, tmp_path / "kopie.db").identisch
