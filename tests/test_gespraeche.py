import json
import random
import time
from pathlib import Path

from eden.config import DEFAULTS
from eden.gateway.anbieter import TestModell
from eden.gateway.gateway import Gateway
from eden.simulation import denken
from eden.simulation import gespraeche as gs
from eden.simulation.erschaffung import neue_welt
from eden.simulation.handeln import system_handeln
from eden.simulation.schleife import Simulation
from eden.speicher import laden, speichern

TAG = 24
ALRIK, BERTA, CEDRIC = 17, 6, 1


def antwortet(stimmung="freundlich", kaputt=False, schweigen=False):
    """Test-Modell, das je nach Gesprächsschritt passend antwortet."""
    def antwort(a):
        if kaputt:
            return "…"
        text = a.nachrichten[-1]["content"]
        if '"sagen"' in text:
            return json.dumps({"sagen": None if schweigen else "Guten Morgen! Hast du genug Holz?"},
                              ensure_ascii=False)
        if '"antwort"' in text:
            return json.dumps({"antwort": "Lass mich in Ruhe." if stimmung == "unfreundlich" else "Ja, danke!",
                               "eindruck": stimmung, "vertrauen": "weniger" if stimmung == "unfreundlich" else "mehr",
                               "merken": "Fragt nach Holz."}, ensure_ascii=False)
        if '"eindruck"' in text:
            return json.dumps({"eindruck": stimmung, "vertrauen": "gleich", "merken": "War kurz angebunden."},
                              ensure_ascii=False)
        return json.dumps({"arbeit": "keine"})
    return antwort


def aufbau(stimmung="freundlich", kaputt=False, pro_tag=1, nur_ki=None, schweigen=False):
    modell = TestModell(antworten=antwortet(stimmung, kaputt, schweigen))
    config = {**DEFAULTS, "ki": {**DEFAULTS["ki"], "standard": "regeln" if nur_ki else "test",
                                 "gespraeche_pro_tag": pro_tag}}
    gateway = Gateway(config, anbieter={"test": modell})
    d = denken.Denken(gateway, config["ki"])
    w = neue_welt(DEFAULTS["welt"])
    for i in nur_ki or []:
        w.bewohner[i].modell = "test"
    w.tick = 10  # 10 Uhr am ersten Tag
    for b in w.bewohner.values():  # alle weit verteilt und beschäftigt …
        b.x, b.y, b.taetigkeit = 5.0 + b.id * 2, 10.0, "holzen"
    for i in (ALRIK, BERTA):  # … nur Alrik und Berta stehen frei beisammen
        b = w.bewohner[i]
        b.x, b.y, b.taetigkeit = 20.5, 35.5, "frei"
    w.bewohner[BERTA].plan = {"tag": 0, "treffen": ALRIK}  # Berta will Alrik treffen
    return w, Simulation(w, systeme=(d.system,)), gateway, modell


def laufen(sim, stunden):
    for _ in range(stunden):
        sim.laufen(1)
        time.sleep(0.03)  # Zeit für die Antworten im Hintergrund


def gespraeche_im_protokoll(w):
    return [e for e in w.neue_ereignisse if e.art == "gespraech"]


# --- Beziehungen ---------------------------------------------------------------------------


def test_beziehung_aendern_und_beschreiben():
    w = neue_welt(DEFAULTS["welt"])
    b, alrik = w.bewohner[BERTA], w.bewohner[ALRIK]
    assert "noch keine besondere Meinung" in gs.beziehung_text(w, b, alrik)
    for _ in range(10):
        gs.beziehung_aendern(b, ALRIK, "unfreundlich", "weniger", "Schreit gern.")
    r = gs.beziehung(b, ALRIK)
    assert r["zuneigung"] == -1.0 and r["vertrauen"] == -1.0 and r["gespraeche"] == 10  # begrenzt
    text = gs.beziehung_text(w, b, alrik)
    assert "nicht leiden" in text and "misstraust ihm" in text and "Schreit gern." in text


# --- Gespräche -----------------------------------------------------------------------------


def test_verabredetes_gespraech():
    w, sim, gw, modell = aufbau()
    laufen(sim, 5)
    gw.schliessen()
    protokoll = gespraeche_im_protokoll(w)
    assert len(protokoll) == 1
    e = protokoll[0]
    assert e.beteiligte == (BERTA, ALRIK)  # Berta hat sich verabredet und spricht an
    assert "Berta und Alrik reden" in e.text and "Hast du genug Holz?" in e.text and "Ja, danke!" in e.text
    assert [a.zweck for a in modell.aufrufe] == ["gespraech"] * 3
    assert [a.bewohner for a in modell.aufrufe] == [BERTA, ALRIK, BERTA]  # jede Seite mit eigenem Modell
    berta, alrik = w.bewohner[BERTA], w.bewohner[ALRIK]
    assert gs.beziehung(alrik, BERTA)["zuneigung"] > 0 and gs.beziehung(alrik, BERTA)["vertrauen"] > 0
    assert gs.beziehung(berta, ALRIK)["notiz"] == "War kurz angebunden."
    assert berta.plan["getroffen"] is True
    assert any(m.art == "gespraech" and m.text.startswith("Ich sagte zu Alrik") for m in berta.gedaechtnis)
    assert any(m.art == "gespraech" and m.text.startswith("Berta sprach mich an") for m in alrik.gedaechtnis)
    assert w.im_gespraech == {}


def test_protokoll_zeigt_aenderung_von_zuneigung_und_vertrauen():
    w, sim, gw, _ = aufbau()
    w.bewohner[BERTA].beziehungen[str(ALRIK)] = {"zuneigung": 0.9, "vertrauen": 0.0, "notiz": "",
                                                 "gespraeche": 0}
    laufen(sim, 5)
    gw.schliessen()
    (e,) = gespraeche_im_protokoll(w)
    berta, alrik = e.daten["beziehung"]
    # Berta: freundlich, Vertrauen gleich – Zuneigung stößt an die Grenze 1, zählt also nur 0,1
    assert berta == {"von": BERTA, "von_name": "Berta", "ueber": ALRIK, "ueber_name": "Alrik",
                     "zuneigung": 0.1, "vertrauen": 0.0}
    assert alrik["von"] == ALRIK and alrik["zuneigung"] == gs.EINDRUCK["freundlich"]
    assert alrik["vertrauen"] == gs.VERTRAUEN["mehr"]


def test_gutes_und_schlechtes_wiegen_gleich():
    ergebnis = {}
    for stimmung in ("freundlich", "unfreundlich"):
        w, sim, gw, _ = aufbau(stimmung=stimmung)
        laufen(sim, 5)
        gw.schliessen()
        alrik = w.bewohner[ALRIK]
        ergebnis[stimmung] = (gs.beziehung(alrik, BERTA)["zuneigung"], gs.beziehung(alrik, BERTA)["vertrauen"],
                              next(m for m in alrik.gedaechtnis if m.art == "gespraech").wichtigkeit)
    gut, schlecht = ergebnis["freundlich"], ergebnis["unfreundlich"]
    assert schlecht[0] < 0 < gut[0] and schlecht[1] < 0 < gut[1]
    assert gut[0] == -schlecht[0] and gut[1] == -schlecht[1] and gut[2] == schlecht[2]
    assert all(gs.EINDRUCK[a] == -gs.EINDRUCK[b] for a, b in (("freundlich", "unfreundlich"),))
    assert gs.VERTRAUEN["mehr"] == -gs.VERTRAUEN["weniger"]


def test_schweigen_ist_erlaubt_und_aendert_nichts():
    w, sim, gw, modell = aufbau(schweigen=True)
    laufen(sim, 5)
    gw.schliessen()
    assert "oder schweigen" in modell.aufrufe[0].nachrichten[1]["content"]
    assert [a.zweck for a in modell.aufrufe] == ["gespraech"]  # keine Antwort, kein Eindruck
    assert gespraeche_im_protokoll(w) == [] and w.im_gespraech == {}
    for i, j in ((ALRIK, BERTA), (BERTA, ALRIK)):
        assert str(j) not in w.bewohner[i].beziehungen
    assert gs._text({"sagen": "null"}, "sagen") == ""


def test_person_ohne_vorgaben_ausser_dem_leitsatz():
    w = neue_welt(DEFAULTS["welt"])
    text = gs.person(w, w.bewohner[BERTA], "Mein Leitsatz.")
    assert "Mein Leitsatz." in text and "eigenes Leben" not in text and "Entscheidungen" not in text


def test_hoechstens_ein_gespraech_am_tag():
    w, sim, gw, _ = aufbau()
    laufen(sim, 5)
    for i in (ALRIK, BERTA):  # wieder frei und beisammen
        w.bewohner[i].taetigkeit = "frei"
    laufen(sim, 5)
    gw.schliessen()
    assert len(gespraeche_im_protokoll(w)) == 1


def test_nachts_wird_nicht_geredet():
    w, sim, gw, modell = aufbau()
    w.tick = 22
    laufen(sim, 1)
    gw.schliessen()
    assert modell.aufrufe == []


def test_nur_ki_bewohner_reden():
    w, sim, gw, modell = aufbau(nur_ki=[BERTA])  # Alrik lebt nach Regeln
    laufen(sim, 5)
    gw.schliessen()
    assert modell.aufrufe == [] and gespraeche_im_protokoll(w) == []


def test_unbrauchbare_antwort_beendet_gespraech():
    w, sim, gw, _ = aufbau(kaputt=True)
    laufen(sim, 5)
    gw.schliessen()
    assert gespraeche_im_protokoll(w) == [] and w.im_gespraech == {}


def test_beziehungen_werden_gespeichert(tmp_path: Path):
    w, sim, gw, _ = aufbau()
    laufen(sim, 5)
    gw.schliessen()
    speichern(w, tmp_path / "w.db")
    geladen = laden(tmp_path / "w.db")
    assert geladen.bewohner[ALRIK].beziehungen == w.bewohner[ALRIK].beziehungen != {}


# --- Besuchen ------------------------------------------------------------------------------


def test_verabredete_gehen_zueinander():
    w = neue_welt(DEFAULTS["welt"])
    w.tick = 16  # Nachmittag: die meisten haben frei
    berta, alrik = w.bewohner[BERTA], w.bewohner[ALRIK]
    berta.plan = {"tag": 0, "treffen": ALRIK, "arbeit": "keine"}
    vorher = abs(berta.x - alrik.x) + abs(berta.y - alrik.y)
    for _ in range(2):
        system_handeln(w, __import__("random").Random(1))
        w.tick += 1
    assert berta.taetigkeit == "besuchen"
    assert abs(berta.x - alrik.x) + abs(berta.y - alrik.y) < vorher or vorher < 2


def test_meinungen_im_tagesplan():
    w = neue_welt(DEFAULTS["welt"])
    gs.beziehung_aendern(w.bewohner[BERTA], ALRIK, "unfreundlich", "weniger", "Hat mich beleidigt.")
    nutzer = denken.tagesplan_anfrage(w, w.bewohner[BERTA]).nachrichten[1]["content"]
    assert "Wie du zu den anderen stehst" in nutzer and "Hat mich beleidigt." in nutzer
    # alle Lebenden stehen darin, die stärksten Gefühle zuerst – auch die ohne Meinung
    zeilen = nutzer.split("Wie du zu den anderen stehst:\n")[1].split("\n\n")[0].splitlines()
    zeilen = [z for z in zeilen if z.startswith("- ")]
    assert len(zeilen) == len(w.bewohner) - 1 and zeilen[0].startswith("- Alrik:")
    assert "noch keine besondere Meinung" in zeilen[1]


def test_unfreundlich_ist_nicht_freundlich():
    assert gs._wahl({"e": "unfreundlich"}, "e", gs.EINDRUCK, "neutral") == "unfreundlich"
    assert gs._wahl({"e": "eher unfreundlich"}, "e", gs.EINDRUCK, "neutral") == "unfreundlich"
    assert gs._wahl({"e": "Freundlich"}, "e", gs.EINDRUCK, "neutral") == "freundlich"
    assert gs._wahl({"e": "weiß nicht"}, "e", gs.EINDRUCK, "neutral") == "neutral"


def test_verhedderte_anfuehrungszeichen_werden_bereinigt():
    sauber = "Ja, die Zeit drängt wirklich."
    for roh in [sauber, f'"{sauber}"', f'„{sauber}“', f'"{sauber}", "eindruck": ',
                f'"{sauber}",', f'{sauber}", "eindruck": "neutral']:
        assert gs._text({"a": roh}, "a") == sauber, roh


def test_test_modell_fuehrt_gespraeche_mit_testsaetzen():
    """Wunsch vom Windows-PC: Mit standard = "test" sollen echte Gespräche entstehen."""
    w, sim, gateway, _ = aufbau()
    from eden.gateway.anbieter import TestModell

    gateway.anbieter["test"] = TestModell()  # ohne eigene Antworten: feste Testsätze
    laufen(sim, 5)
    (g,) = gespraeche_im_protokoll(w)
    assert "Wie läuft die Arbeit?" in g.text and "Gut, danke" in g.text


def test_rede_ist_sichtbar_solange_das_gespraech_laeuft():
    w, sim, gw, _ = aufbau()
    gesehen = []
    for _ in range(5):
        laufen(sim, 1)
        gesehen.append({k: dict(v) for k, v in w.reden.items()})
    gw.schliessen()
    assert {BERTA: {"mit": ALRIK, "text": "Guten Morgen! Hast du genug Holz?"}} in gesehen
    assert any(s.get(ALRIK) == {"mit": BERTA, "text": "Ja, danke!"} for s in gesehen)
    assert w.reden == {}  # nach dem Gespräch wieder leer


def _suche(abstand, taetigkeit, schon_geredet=False):
    w, _, gw, _ = aufbau()
    g = gs.Gespraeche(gw, {"gespraeche_pro_tag": 1})
    berta, alrik = w.bewohner[BERTA], w.bewohner[ALRIK]
    if schon_geredet:
        g._zaehler(w)[ALRIK] = 1  # Alrik hatte heute schon ein Gespräch
    alrik.taetigkeit, alrik.x = taetigkeit, alrik.x + abstand
    berta.taetigkeit = "besuchen"
    g.beginnen(w, random.Random(1), lambda b: "test")
    gw.schliessen()
    return berta, alrik


def test_aufgesuchter_wird_auch_unterwegs_angesprochen():
    """Welt 54644, Tag 30–92: 152 von 154 Suchen endeten mit „gefunden, war unterwegs“ – kein Gespräch.
    Wer jemanden aufsucht, spricht ihn an, auch wenn der unterwegs ist und schon ein Gespräch hatte."""
    berta, alrik = _suche(2.5, "unterwegs", schon_geredet=True)
    assert berta.plan["getroffen"] is True and alrik.taetigkeit == "reden"


def test_schlafende_versammelte_und_ferne_werden_nicht_angesprochen():
    for abstand, taetigkeit in ((0.0, "schlafen"), (0.0, "versammlung"), (4.0, "unterwegs")):
        berta, alrik = _suche(abstand, taetigkeit)
        assert not berta.plan.get("getroffen") and alrik.taetigkeit == taetigkeit
