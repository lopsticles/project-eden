import json
import random
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from eden.config import DEFAULTS
from eden.gateway.anbieter import TestModell
from eden.gateway.gateway import Gateway
from eden.server.app import erstelle_app
from eden.server.laufzeit import Laufzeit
from eden.simulation import arbeit, bauen, beduerfnisse, denken, eingriffe
from eden.simulation.erschaffung import neue_welt
from eden.simulation.karte import WIESE
from eden.simulation.schleife import STANDARD_SYSTEME, Simulation, systeme_mit_ki
from eden.speicher import laden, speichern

BERTA = 6


def welt():
    return neue_welt(DEFAULTS["welt"])


def brunnen(w):
    return next(o for o in w.orte.values() if o.art == "brunnen")


def test_katalog_und_namen():
    assert bauen.bauart("Haus").name == "haus" and bauen.bauart("huette").name == "hütte"
    assert bauen.bauart("Schuppen").name == "unterstand" and bauen.bauart("Burg") is None
    text = bauen.katalog_text()
    assert "- haus:" in text and "100 Holz" in text and "50 Stein" in text


def test_platz_ist_frei_und_wiederholbar():
    w = welt()
    nahe = (brunnen(w).x, brunnen(w).y)
    art = bauen.KATALOG["haus"]
    platz = bauen.platz_finden(w, art, nahe)
    assert platz == bauen.platz_finden(w, art, nahe)  # gleiche Welt, gleicher Platz
    x, y, tuer, tx, ty = platz
    assert all(w.karte[j][i] == WIESE for i in range(x, x + 3) for j in range(y, y + 2))
    assert tuer in "nosw" and not (x <= tx < x + 3 and y <= ty < y + 2)  # Tür-Zelle liegt davor


def test_anlegen_ueberlappt_nicht():
    w = welt()
    b = w.bewohner[BERTA]
    nahe = (brunnen(w).x, brunnen(w).y)
    a = bauen.anlegen(w, b, bauen.KATALOG["haus"], "Bertas Haus", nahe, [BERTA])
    c = bauen.anlegen(w, b, bauen.KATALOG["scheune"], "", nahe)
    assert a.name == "Bertas Haus" and a.art == "haus" and a.bau["besitzer"] == [BERTA]
    assert c.name == "Scheune von Berta" and c.bau["besitzer"] == []
    zellen = [{(i, j) for i in range(o.bau["flaeche"][0], o.bau["flaeche"][0] + o.bau["flaeche"][2])
               for j in range(o.bau["flaeche"][1], o.bau["flaeche"][1] + o.bau["flaeche"][3])} for o in (a, c)]
    assert not zellen[0] & zellen[1]
    begonnen = [e for e in w.neue_ereignisse if e.art == "bau"]
    assert len(begonnen) == 2 and begonnen[0].daten["stand"] == "begonnen"
    assert "Berta beginnt mit dem Bau: Bertas Haus (haus, für Berta)" in begonnen[0].text
    assert bauen.besitzer_text(w, c) == "für alle"


def test_abstand_zu_lager_und_lagerfeuer():
    w = welt()
    for art in ("lager", "schlafplatz"):
        o = next(o for o in w.orte.values() if o.art == art)
        x, y, *_ = bauen.platz_finden(w, bauen.KATALOG["unterstand"], (o.x, o.y))
        zellen = [(i, j) for i in range(x, x + 2) for j in range(y, y + 1)]
        assert all(max(abs(i - o.x), abs(j - o.y)) > 2 for i, j in zellen)


def test_kein_platz():
    w = welt()
    w.karte = ["~" * w.breite for _ in w.karte]  # alles Wasser
    grund = bauen.anlegen(w, w.bewohner[BERTA], bauen.KATALOG["hütte"], "", (10, 10))
    assert isinstance(grund, str) and "keinen freien Platz" in grund


def test_fortschritt_braucht_arbeit_und_material():
    w = welt()
    ort = bauen.anlegen(w, w.bewohner[BERTA], bauen.KATALOG["hütte"], "", (brunnen(w).x, brunnen(w).y))
    ort.bau["arbeit"] = 30.0
    bauen.aktualisieren(w, ort)
    assert ort.bau["fortschritt"] == 0.0 and bauen.fehlt(ort) == {"stunden": 0.0, "holz": 40.0, "stein": 0.0}
    ort.bau["material"]["holz"] = 20.0
    bauen.aktualisieren(w, ort)
    assert ort.bau["fortschritt"] == 0.5 and not bauen.ist_fertig(ort)
    ort.bau["material"]["holz"] = 40.0
    bauen.aktualisieren(w, ort)
    bauen.aktualisieren(w, ort)  # „fertig“ nur einmal melden
    assert bauen.ist_fertig(ort) and ort.bau["fertig"] == w.tick
    assert [e.daten["stand"] for e in w.neue_ereignisse if e.art == "bau"] == ["begonnen", "fertig"]


def test_gebaeude_werden_gespeichert(tmp_path: Path):
    w = welt()
    ort = bauen.anlegen(w, w.bewohner[BERTA], bauen.KATALOG["haus"], "Haus am Brunnen",
                        (brunnen(w).x, brunnen(w).y), [BERTA])
    speichern(w, tmp_path / "w.db")
    geladen = laden(tmp_path / "w.db")
    assert geladen.orte[ort.id] == ort and geladen.orte[1].bau == {}


def test_alte_welt_wird_aktualisiert(tmp_path: Path):
    pfad = tmp_path / "alt.db"
    speichern(welt(), pfad)
    with sqlite3.connect(pfad) as db:  # wie vor Phase 7: ohne Spalte „bau“
        db.executescript("""
            CREATE TABLE orte_alt (id INTEGER PRIMARY KEY, art TEXT NOT NULL, name TEXT NOT NULL,
                                   x INTEGER NOT NULL, y INTEGER NOT NULL, vorrat TEXT NOT NULL);
            INSERT INTO orte_alt SELECT id, art, name, x, y, vorrat FROM orte;
            DROP TABLE orte;
            ALTER TABLE orte_alt RENAME TO orte;
            UPDATE meta SET wert = '13' WHERE schluessel = 'schema';""")
    w = laden(pfad)
    assert all(o.bau == {} for o in w.orte.values())
    speichern(w, pfad)


def test_schnittstelle(tmp_path: Path):
    w = welt()
    ort = bauen.anlegen(w, w.bewohner[BERTA], bauen.KATALOG["scheune"], "Große Scheune",
                        (brunnen(w).x, brunnen(w).y))
    ort.bau["arbeit"], ort.bau["material"] = 60.0, {"holz": 150.0, "stein": 30.0}
    bauen.aktualisieren(w, ort)
    speichern(w, tmp_path / "w.db")
    with TestClient(erstelle_app(Laufzeit(tmp_path / "w.db", pausiert=True), live_intervall=0.02)) as c:
        karte = c.get("/api/karte").json()
        with c.websocket_connect("/api/live") as ws:
            hallo = ws.receive_json()
    (g,) = [o for o in karte["orte"] if o["id"] == ort.id]
    x, y, b, _ = ort.bau["flaeche"]
    assert g["art"] == "scheune" and g["fortschritt"] == 0.5 and g["tuer"] == ort.bau["tuer"]
    assert g["flaeche"]["breite"] == b == 4 and len(g["flaeche"]["zellen"]) == 12 and g["besitzer"] == []
    assert next(o for o in karte["orte"] if o["art"] == "brunnen")["tuer"] is None
    bau = hallo["bauten"][str(ort.id)]
    assert bau == {"art": "scheune", "name": "Große Scheune", "flaeche": {"x": x, "y": y, "breite": 4, "hoehe": 3},
                   "tuer": ort.bau["tuer"], "fortschritt": 0.5, "besitzer": [], "verschlossen": False,
                   "vorrat": {}}


# --- Bauen als Handlung (7.2) --------------------------------------------------------------

TAG = 24
ALRIK = 17


def ki_welt(plaene, w=None):
    """Welt + Simulation mit Test-Modell; `plaene[bewohner]` = Tagesplan (sonst „nichts“)."""
    def antwort(a):
        if a.zweck == "tagesplan":
            return json.dumps(plaene.get(a.bewohner, {"tun": "nichts"}), ensure_ascii=False)
        return json.dumps({"tun": None})
    config = {**DEFAULTS, "ki": {**DEFAULTS["ki"], "standard": "test", "gespraeche_pro_tag": 0}}
    gateway = Gateway(config, anbieter={"test": TestModell(antworten=antwort)})
    w = w or welt()
    return w, Simulation(w, systeme_mit_ki(denken.Denken(gateway, config["ki"]))), gateway


def huette_aus_dem_lager(**mehr):
    return {"tun": "bauen", "von": 7, "bis": 20, "vorhaben": "Eine Hütte bauen.",
            "bau": {"art": "Hütte", "name": "Bertas Hütte", "wo": "Brunnen", "fuer": "mich",
                    "material": "lager", **mehr}}


def test_bauen_bis_fertig():
    w, sim, gw = ki_welt({BERTA: huette_aus_dem_lager()})
    lager = next(o for o in w.orte.values() if o.art == "lager")
    holz_vorher = lager.vorrat["holz"]
    taetigkeiten = set()
    for _ in range(4 * TAG):
        sim.tick()
        taetigkeiten.add(w.bewohner[BERTA].taetigkeit)
    gw.schliessen()
    (h,) = bauen.gebaeude(w)
    assert h.name == "Bertas Hütte" and h.bau["besitzer"] == [BERTA] and bauen.ist_fertig(h)
    assert h.bau["material"]["holz"] == 40 and lager.vorrat["holz"] <= holz_vorher - 40
    assert "bauen" in taetigkeiten
    genommen = [e for e in w.neue_ereignisse if e.art == "nehmen"]
    assert genommen and all(e.daten["bau"] == h.id for e in genommen)
    assert "(für Bertas Hütte)" in genommen[0].text
    assert [e.daten["stand"] for e in w.neue_ereignisse if e.art == "bau"] == ["begonnen", "fertig"]
    # Am nächsten Tag ist die Baustelle fertig – „weiterbauen“ an ihr wird abgelehnt
    grund = bauen.aus_antwort(w, w.bewohner[ALRIK], {"an": "Bertas Hütte"})
    assert grund == (None, "Ich wollte an Bertas Hütte weiterbauen, aber es ist schon fertig.")


def test_ohne_material_wird_aufgehoert():
    w, sim, gw = ki_welt({BERTA: huette_aus_dem_lager(material="habe")})
    sim.laufen(TAG)
    gw.schliessen()
    (h,) = bauen.gebaeude(w)
    assert h.bau["fortschritt"] == 0 and w.bewohner[BERTA].plan["bau"]["stand"] == "ende"
    assert any("aber bei mir war kein Holz mehr" in e.text for e in w.bewohner[BERTA].gedaechtnis)


def test_unmoegliches_wird_abgelehnt():
    w, sim, gw = ki_welt({BERTA: {"tun": "bauen", "bau": {"art": "Burg"}},
                          ALRIK: {"tun": "bauen", "bau": {"an": "Luftschloss"}}})
    sim.laufen(8)
    gw.schliessen()
    assert not bauen.gebaeude(w)
    assert w.bewohner[BERTA].plan["abgelehnt"] == "Ich wollte „Burg“ bauen, aber das kann man hier nicht bauen."
    assert "Luftschloss" in w.bewohner[ALRIK].plan["abgelehnt"]


def test_gemeinsam_bauen_und_habe():
    w = welt()
    w.bewohner[ALRIK].habe = {"holz": 25.0, "stein": 10.0}
    plaene = {BERTA: huette_aus_dem_lager(art="Haus", name="Gemeinschaftshaus", fuer="alle"),
              ALRIK: {"tun": "bauen", "von": 7, "bis": 20, "bau": {"an": "Gemeinschaftshaus"}}}
    w, sim, gw = ki_welt(plaene, w)
    sim.laufen(TAG)
    gw.schliessen()
    (h,) = bauen.gebaeude(w)
    assert h.bau["besitzer"] == [] and w.bewohner[ALRIK].habe == {"holz": 0.0, "stein": 0.0}
    assert h.bau["arbeit"] > 0 and 0 < h.bau["fortschritt"] < 1


def test_prompt_zeigt_katalog_und_baustellen():
    w = welt()
    bauen.anlegen(w, w.bewohner[BERTA], bauen.KATALOG["haus"], "Bertas Haus", (30, 30), [BERTA])
    nutzer = denken.tagesplan_anfrage(w, w.bewohner[ALRIK]).nachrichten[1]["content"]
    assert "- bauen:" in nutzer and "  - scheune:" in nutzer and '"bau": {"art"' in nutzer
    assert "Baustellen: Bertas Haus (haus, für Berta, zu 0% fertig, fehlen 100 Holz, 50 Stein, etwa 80 Stunden Arbeit)" in nutzer
    kontrolle = denken.tagesplan_anfrage(w, w.bewohner[ALRIK], gesellschaft=False).nachrichten[1]["content"]
    assert "bauen" not in kontrolle


def test_bauen_wird_nachgespielt(tmp_path: Path, monkeypatch):
    from eden.ki_einrichtung import einrichten
    from eden.nachspiel import nachspielen

    plaene = {BERTA: huette_aus_dem_lager(), ALRIK: {"tun": "bauen", "bau": {"an": "Bertas Hütte"}}}

    def antwort(a):
        if a.zweck == "tagesplan":
            return json.dumps(plaene.get(a.bewohner, {"tun": "nichts"}), ensure_ascii=False)
        return json.dumps({"tun": None})
    original = Gateway.__init__
    monkeypatch.setattr(Gateway, "__init__", lambda self, c, protokoll=None, preise=None, anbieter=None:
                        original(self, c, protokoll, preise, {"test": TestModell(antworten=antwort)}))
    quelle = tmp_path / "w.db"
    speichern(welt(), quelle)
    w = laden(quelle)
    config = {**DEFAULTS, "ki": {**DEFAULTS["ki"], "standard": "test", "gespraeche_pro_tag": 0},
              "anbieter": {"test": {"art": "test"}}}
    systeme, gateway, d = einrichten(w, config, quelle)
    Simulation(w, systeme).laufen(4 * TAG, quelle)
    d.abschliessen(w)
    speichern(w, quelle)
    gateway.schliessen()
    assert bauen.ist_fertig(next(iter(bauen.gebaeude(laden(quelle)))))
    assert nachspielen(quelle, tmp_path / "k.db").identisch


# --- Wirkung (7.3): Schlafen, Schatten -----------------------------------------------------

WINTER = 270 * TAG  # erster Wintertag, 0 Uhr


def fertig(w, art, name, besitzer=None, nahe=None):
    ort = bauen.anlegen(w, w.bewohner[BERTA], bauen.KATALOG[art], name,
                        nahe or (brunnen(w).x, brunnen(w).y), besitzer)
    a = bauen.KATALOG[art]
    ort.bau["arbeit"], ort.bau["material"] = a.stunden, {"holz": a.holz, "stein": a.stein}
    bauen.aktualisieren(w, ort)
    return ort


def test_schlafplatz_waehlen():
    w = welt()
    b, alrik = w.bewohner[BERTA], w.bewohner[ALRIK]
    baustelle = bauen.anlegen(w, b, bauen.KATALOG["haus"], "Rohbau", (30, 30))
    assert "noch nicht fertig" in bauen.schlafplatz_waehlen(w, b, "Rohbau") and b.schlafplatz is None
    assert "kann man nicht schlafen" in bauen.schlafplatz_waehlen(w, b, "Brunnen")
    h = fertig(w, "hütte", "Bertas Hütte", [BERTA])
    assert bauen.schlafplatz_waehlen(w, b, "bertas hütte") == "" and b.schlafplatz == h.id
    h.bau["verschlossen"] = True
    assert "verschlossen" in bauen.schlafplatz_waehlen(w, alrik, "Bertas Hütte")
    h.bau["eingelassen"] = [ALRIK]
    assert bauen.schlafplatz_waehlen(w, alrik, "Bertas Hütte") == ""
    assert bauen.schlafplatz_waehlen(w, b, None) == "" and b.schlafplatz == h.id  # bleibt
    assert bauen.schlafplatz_waehlen(w, b, "Lagerfeuer") == "" and b.schlafplatz is None
    assert baustelle.id not in (b.schlafplatz, alrik.schlafplatz)


def test_prompt_zeigt_schlafplaetze_erst_wenn_es_welche_gibt():
    w = welt()
    nutzer = denken.tagesplan_anfrage(w, w.bewohner[ALRIK]).nachrichten[1]["content"]
    assert "Schlafplatz (" not in nutzer and '"schlafplatz"' not in nutzer
    fertig(w, "haus", "Langhaus")
    nutzer = denken.tagesplan_anfrage(w, w.bewohner[ALRIK]).nachrichten[1]["content"]
    assert "Lagerfeuer oder Langhaus (haus, 4 Plätze, für alle)" in nutzer
    assert "Du schläfst jetzt: Lagerfeuer." in nutzer and '"schlafplatz": "Name oder null (bleibt)"' in nutzer
    plan = denken.plan_pruefen(w, w.bewohner[ALRIK], {"tun": "nichts", "schlafplatz": "Langhaus"}, 0)
    assert plan["abgelehnt"] == "" and w.bewohner[ALRIK].schlafplatz is not None


def test_nachts_im_eigenen_gebaeude_wer_zuerst_kommt():
    w = welt()
    h = fertig(w, "hütte", "Kleine Hütte")
    feuer = next(o for o in w.orte.values() if o.art == "schlafplatz")
    for i in (1, 2, 3):
        w.bewohner[i].schlafplatz = h.id
    sim = Simulation(w, STANDARD_SYSTEME)
    sim.laufen(TAG + 2)  # bis 2 Uhr nachts
    drin = sorted(i for i, x in w.bewohner.items() if x.taetigkeit == "schlafen" and x.ziel == h.id)
    assert drin == [1, 2] and w.bewohner[3].ziel == feuer.id
    assert any("alle Plätze waren belegt" in e.text for e in w.bewohner[3].gedaechtnis)
    assert all(bauen.drinnen(w, w.bewohner[i]) is h for i in (1, 2))


def test_im_haus_friert_man_nicht_und_erholt_sich_besser():
    w = welt()
    w.tick = WINTER
    next(o for o in w.orte.values() if o.art == "lager").vorrat["holz"] = 0.0
    haus, huette = fertig(w, "haus", "Haus"), fertig(w, "hütte", "Hütte", nahe=(10, 40))
    feuer = next(o for o in w.orte.values() if o.art == "schlafplatz")
    werte = {}
    for name, ort in (("feuer", feuer), ("hütte", huette), ("haus", haus)):
        b = w.bewohner[BERTA]
        b.x, b.y, b.ziel, b.taetigkeit = ort.x + 0.5, ort.y + 0.5, ort.id, "schlafen"
        b.beduerfnisse["energie"] = 20.0
        beduerfnisse.system_beduerfnisse(w, None)
        werte[name] = b.beduerfnisse["energie"] - 20.0
    assert werte["feuer"] == 3.5 and werte["hütte"] == 7.0 and werte["haus"] == 8.75


def test_schatten_und_feuer():
    w = welt()
    eingriffe.duerre(w, 10, 1.0)
    u = fertig(w, "unterstand", "Schattendach")
    b = w.bewohner[BERTA]
    b.beduerfnisse["durst"], b.taetigkeit = 80.0, "verweilen"
    b.x, b.y, b.ziel = u.x + 0.5, u.y + 0.5, u.id
    beduerfnisse.system_beduerfnisse(w, None)
    assert b.beduerfnisse["durst"] == 77.5  # ohne Hitze: 2,5 je Stunde (sonst 3,75)
    # Im Winter brennt das Lagerfeuer nur, wenn dort jemand schläft
    w.tick = WINTER + 2
    lager = next(o for o in w.orte.values() if o.art == "lager")
    h = fertig(w, "haus", "Haus")
    for x in w.bewohner.values():
        x.taetigkeit, x.ziel = "schlafen", h.id
    holz = lager.vorrat["holz"]
    arbeit.system_wirtschaftsjahr(w, None)
    assert lager.vorrat["holz"] == holz


def test_schlafplatz_wird_gespeichert(tmp_path: Path):
    w = welt()
    w.bewohner[BERTA].schlafplatz = fertig(w, "hütte", "Hütte").id
    speichern(w, tmp_path / "w.db")
    assert laden(tmp_path / "w.db").bewohner[BERTA].schlafplatz == w.bewohner[BERTA].schlafplatz


# --- Wirkung (7.3): Scheune, Besitz, Einbruch -----------------------------------------------


def morgens(w, plaene):
    """Pläne direkt setzen (wie aus einer KI-Antwort) und ab 8 Uhr nach Regeln laufen lassen."""
    w.tick = 8
    for i, daten in plaene.items():
        w.bewohner[i].plan = denken.plan_pruefen(w, w.bewohner[i], {"tun": "nichts", **daten}, 0)
    return Simulation(w, STANDARD_SYSTEME)


def test_scheune_hat_eigenen_vorrat():
    w = welt()
    s = fertig(w, "scheune", "Dorfscheune")
    w.bewohner[BERTA].habe = {"holz": 12.0}
    sim = morgens(w, {BERTA: {"austausch": {"art": "ablegen", "ware": "holz", "menge": 12, "wo": "Dorfscheune"}},
                      ALRIK: {"austausch": {"art": "nehmen", "ware": "holz", "menge": 5, "wo": "dorfscheune"}}})
    sim.laufen(6)
    assert s.vorrat["holz"] == 7.0 and w.bewohner[ALRIK].habe["holz"] == 5.0
    texte = [e.text for e in w.neue_ereignisse if e.art in ("ablegen", "nehmen")]
    assert "Berta legt 12 Holz in Dorfscheune." in texte and "Alrik nimmt 5 Holz aus Dorfscheune." in texte
    assert "Scheunen: Dorfscheune (für alle): 7 Holz." in denken.lage_text(w)
    _, grund = denken.austausch.pruefen(w, w.bewohner[ALRIK], {"art": "nehmen", "ware": "holz", "menge": 1,
                                                               "wo": "Brunnen"})
    assert "dort gibt es keinen Vorrat" in grund


def test_verschlossen_und_einbruch():
    w = welt()
    s = fertig(w, "scheune", "Bertas Scheune", [BERTA])
    s.vorrat["nahrung"] = 40.0
    assert bauen.verwalten(w, w.bewohner[ALRIK], {"an": "Bertas Scheune", "verschliessen": True}) \
        == "Ich wollte Bertas Scheune verwalten, aber es gehört mir nicht."
    assert bauen.verwalten(w, w.bewohner[BERTA], {"an": "Bertas Scheune", "verschliessen": True}) == ""
    assert s.bau["verschlossen"] and w.neue_ereignisse[-1].text == "Berta schließt ab: Bertas Scheune."
    nehmen = {"art": "nehmen", "ware": "nahrung", "menge": 10, "wo": "Bertas Scheune"}
    sim = morgens(w, {ALRIK: {"austausch": nehmen}, 3: {"austausch": {**nehmen, "einbrechen": True}},
                      BERTA: {"tun": "gehen", "wo": "Bertas Scheune", "von": 8, "bis": 20}})  # bleibt dort
    sim.laufen(6)
    assert any("aber es ist verschlossen" in e.text for e in w.bewohner[ALRIK].gedaechtnis)
    (einbruch,) = [e for e in w.neue_ereignisse if e.art == "einbruch"]
    assert einbruch.text == "Agnes bricht in Bertas Scheune ein und nimmt 10 Nahrung." and s.vorrat["nahrung"] == 30
    assert any(e.text == f"Ich sah: {einbruch.text}" for e in w.bewohner[BERTA].gedaechtnis)  # gesehen
    # Wer es nicht gesehen hat, bemerkt es beim nächsten Mal am Gebäude
    s.bau["besitzer"].append(ALRIK)
    a = w.bewohner[ALRIK]
    a.x, a.y, a.ziel, a.taetigkeit = s.x + 0.5, s.y + 0.5, s.id, "verweilen"
    bauen.system_bauten(w, None)
    bauen.system_bauten(w, None)  # nur einmal
    bemerkt = [e for e in a.gedaechtnis if e.art == "einbruch"]
    assert [e.text for e in bemerkt] == ["Jemand ist in Bertas Scheune eingebrochen: es fehlen 10 Nahrung."]


def test_verwalten():
    w = welt()
    h = fertig(w, "haus", "Bertas Haus", [BERTA])
    oeffentlich = fertig(w, "hütte", "Gemeindehütte", nahe=(10, 40))
    b = w.bewohner[BERTA]
    assert "gehört allen" in bauen.verwalten(w, b, {"an": "Gemeindehütte", "verschliessen": True})
    assert not oeffentlich.bau["verschlossen"]
    assert bauen.verwalten(w, b, {"an": "Bertas Haus", "verschliessen": "true", "einlassen": "Alrik und Cedric"}) == ""
    assert h.bau["verschlossen"] and h.bau["eingelassen"] == [1, ALRIK]
    assert bauen.darf_hinein(h, w.bewohner[ALRIK]) and not bauen.darf_hinein(h, w.bewohner[3])
    bauen.verwalten(w, b, {"an": "Bertas Haus", "aussperren": "Cedric"})
    assert h.bau["eingelassen"] == [ALRIK]
    text = bauen.eigene_text(w, b)
    assert text.startswith("Deine Gebäude: Bertas Haus (haus, verschlossen, eingelassen: Alrik).")
    nutzer = denken.tagesplan_anfrage(w, b).nachrichten[1]["content"]
    assert '"gebaeude": {"an"' in nutzer
    assert '"gebaeude"' not in denken.tagesplan_anfrage(w, w.bewohner[ALRIK]).nachrichten[1]["content"]
    bauen.verwalten(w, b, {"an": "Bertas Haus", "besitzer": "alle"})
    assert h.bau["besitzer"] == [] and not h.bau["verschlossen"]
    assert w.neue_ereignisse[-1].daten["stand"] == "verwaltet"


# --- Wirkung (7.3): Werkstatt, Werkzeug -----------------------------------------------------


def test_werkzeug_nur_mit_werkstatt():
    w = welt()
    assert "werkzeug" not in arbeit.moegliche_arbeiten(w)
    bauen.anlegen(w, w.bewohner[BERTA], bauen.KATALOG["werkstatt"], "Rohbau", (30, 30))
    assert "werkzeug" not in arbeit.moegliche_arbeiten(w)  # erst, wenn sie fertig ist
    ws = fertig(w, "werkstatt", "Schmiede", [BERTA], nahe=(10, 40))
    assert "werkzeug" in arbeit.moegliche_arbeiten(w)
    assert "- werkzeug: Werkzeug herstellen in Schmiede" in denken.tagesplan_anfrage(
        w, w.bewohner[ALRIK]).nachrichten[1]["content"]
    ws.bau["verschlossen"] = True
    plan = denken.plan_pruefen(w, w.bewohner[ALRIK], {"tun": "werkzeug"}, 0)
    assert plan["tun"] is None and plan["abgelehnt"] == "Ich wollte Werkzeug herstellen, aber Schmiede ist verschlossen."


def test_werkzeug_in_der_werkstatt_in_die_man_darf():
    """Dauerbetrieb ab Tag 207: Heinrichs verschlossene Werkstatt wurde allen angeboten; eine offene
    daneben hätte nie gezählt, weil nur die erste fertige galt."""
    w = welt()
    zu = fertig(w, "werkstatt", "Heinrichs_Werkstatt", [BERTA], nahe=(10, 40))
    zu.bau["verschlossen"] = True
    alrik = w.bewohner[ALRIK]
    assert "werkzeug" not in arbeit.moegliche_arbeiten(w, alrik)
    assert "Werkzeug herstellen in" not in denken.tagesplan_anfrage(w, alrik).nachrichten[1]["content"]
    assert arbeit.moegliche_arbeiten(w, w.bewohner[BERTA])["werkzeug"][0] is zu  # die Besitzerin darf
    offen = fertig(w, "werkstatt", "Agnes_Werkstatt", [], nahe=(40, 40))
    assert arbeit.moegliche_arbeiten(w, alrik)["werkzeug"][0] is offen
    assert arbeit.moegliche_arbeiten(w)["werkzeug"][0] is offen


def test_werkzeug_herstellen_aus_dem_lager():
    w = welt()
    fertig(w, "werkstatt", "Schmiede")
    lager = next(o for o in w.orte.values() if o.art == "lager")
    lager.vorrat["stein"] = 10.0
    holz = lager.vorrat["holz"]
    sim = morgens(w, {BERTA: {"tun": "werkzeug", "von": 8, "bis": 20}})
    sim.laufen(12)
    hergestellt = lager.vorrat.get("werkzeug", 0.0)
    assert 1 <= hergestellt <= 3
    assert lager.vorrat["holz"] == pytest.approx(holz - 2 * hergestellt, abs=0.01)
    assert lager.vorrat["stein"] == pytest.approx(10 - hergestellt, abs=0.01)
    assert any(e.art == "werkzeug" and "(fürs Lager)" in e.text for e in w.neue_ereignisse)


def test_mit_werkzeug_geht_es_schneller():
    w = welt()
    holzplatz = next(o for o in w.orte.values() if o.art == "holzplatz")
    lager = next(o for o in w.orte.values() if o.art == "lager")
    b = w.bewohner[BERTA]
    vorher = lager.vorrat["holz"]
    arbeit.arbeite(w, b, "holzen", holzplatz, 60)
    ohne = lager.vorrat["holz"] - vorher
    b.habe["werkzeug"] = 1.0
    arbeit.arbeite(w, b, "holzen", holzplatz, 60)
    mit = lager.vorrat["holz"] - vorher - ohne
    assert mit / ohne == pytest.approx(1.5, abs=0.001) and b.habe["werkzeug"] == 0.98


@pytest.mark.parametrize("material", ["habe", "lager"])
def test_kleiner_materialrest_wird_noch_verbaut(material):
    """Fehlte nach dem Runden weniger als 0,05, blieb der Bau für immer bei 99,9 % stehen."""
    w = welt()
    b = w.bewohner[BERTA]
    ort = bauen.anlegen(w, b, bauen.KATALOG["hütte"], "", (brunnen(w).x, brunnen(w).y))
    ort.bau["material"]["holz"] = 39.968
    ort.bau["arbeit"] = 29.9
    bauen.aktualisieren(w, ort)
    lager = next(o for o in w.orte.values() if o.art == "lager")
    (b.habe if material == "habe" else lager.vorrat)["holz"] = 5.0
    vorhaben = {"ort": ort.id, "material": material}
    for _ in range(200):
        if not bauen.schritt(w, b, vorhaben, 60, 1, random.Random(1)):
            break
    assert bauen.ist_fertig(ort), (ort.bau, bauen.fehlt(ort))


def test_verschlossen_wird_nur_einmal_gemerkt_auch_ueber_neue_tagesplaene():
    w = welt()
    alrik = w.bewohner[ALRIK]
    h = fertig(w, "hütte", "Bertas Hütte", [BERTA])
    alrik.schlafplatz, h.bau["verschlossen"] = h.id, True

    def gemerkt():
        return sum("war verschlossen" in e.text for e in alrik.gedaechtnis)

    for tag in range(3):  # jede Nacht ein neuer Tagesplan
        alrik.plan = {**bauen.gemerktes(alrik.plan), "tag": tag}
        assert bauen.schlafplatz(w, alrik) is None
    assert gemerkt() == 1
    h.bau["eingelassen"] = [ALRIK]  # es ändert sich: er kommt hinein …
    assert bauen.schlafplatz(w, alrik) is h
    h.bau["eingelassen"] = []  # … und wird wieder ausgesperrt → neue Meldung
    assert bauen.schlafplatz(w, alrik) is None and gemerkt() == 2


def test_rundungsfalle_bei_der_arbeitsgrenze():
    """Dauerbetrieb ab Tag ~126: Agnes_Werkstatt mit 26,833 Stein erlaubte 40,2495 Stunden Arbeit,
    gespeichert wurden 40,249. Es galt für immer „noch Arbeit möglich“, ohne Fortschritt – und wer
    Steine mitbrachte, kam nie dazu, sie einzubringen (84 Bewohnertage)."""
    w = welt()
    b = w.bewohner[BERTA]
    ort = bauen.anlegen(w, b, bauen.KATALOG["werkstatt"], "Agnes_Werkstatt", (brunnen(w).x, brunnen(w).y))
    ort.bau["material"] = {"holz": 80.0, "stein": 26.833}
    ort.bau["arbeit"] = 40.249
    bauen.aktualisieren(w, ort)
    b.habe = {"stein": 34.0}
    b.x, b.y = ort.x + 0.5, ort.y + 0.5
    vorhaben = {"ort": ort.id, "material": "habe"}
    assert bauen.schritt(w, b, vorhaben, 60, 1, random.Random(1))
    assert ort.bau["material"]["stein"] == pytest.approx(60.0) and b.habe["stein"] == pytest.approx(0.833)
    vorher = ort.bau["arbeit"]
    assert bauen.schritt(w, b, vorhaben, 60, 1, random.Random(1))
    assert ort.bau["arbeit"] > vorher  # und es geht voran
    for _ in range(200):
        if not bauen.schritt(w, b, vorhaben, 60, 1, random.Random(1)):
            break
    assert bauen.ist_fertig(ort)


def test_ohne_material_an_der_grenze_wird_es_gemerkt():
    w = welt()
    b = w.bewohner[BERTA]
    ort = bauen.anlegen(w, b, bauen.KATALOG["werkstatt"], "Agnes_Werkstatt", (brunnen(w).x, brunnen(w).y))
    ort.bau["material"] = {"holz": 80.0, "stein": 26.833}
    ort.bau["arbeit"] = 40.249
    bauen.aktualisieren(w, ort)
    b.habe = {}
    assert not bauen.schritt(w, b, {"ort": ort.id, "material": "habe"}, 60, 1, random.Random(1))
    assert "aber bei mir war kein Stein mehr" in b.gedaechtnis[-1].text


# --- Aufbewahren ---------------------------------------------------------------------------


def test_aufbewahren_grenze_nach_eigenem_gebaeude():
    w = welt()
    berta = w.bewohner[BERTA]
    assert bauen.aufbewahren_grenze(w, berta) == 30
    fertig(w, "werkstatt", "Werkstatt", [BERTA])
    fertig(w, "hütte", "Hütte für alle")  # gehört niemandem allein
    assert bauen.aufbewahren_grenze(w, berta) == 30
    halb = bauen.anlegen(w, berta, bauen.KATALOG["haus"], "Rohbau", (brunnen(w).x, brunnen(w).y), [BERTA])
    assert bauen.aufbewahren_grenze(w, berta) == 30  # unfertig zählt nicht
    fertig(w, "hütte", "Bertas Hütte", [BERTA])
    assert bauen.aufbewahren_grenze(w, berta) == 150
    halb.bau["arbeit"], halb.bau["material"] = 80, {"holz": 100, "stein": 50}
    bauen.aktualisieren(w, halb)
    assert bauen.aufbewahren_grenze(w, berta) == 300
    fertig(w, "scheune", "Bertas Scheune", [BERTA])
    assert bauen.aufbewahren_grenze(w, berta) is None
    assert "Du kannst beliebig viel aufbewahren." in bauen.aufbewahren_text(w, berta)
    assert "Du kannst höchstens 30 je Ware aufbewahren." in bauen.aufbewahren_text(w, w.bewohner[ALRIK])


def test_ueberschuss_kommt_ins_lager_einmal_gemeldet():
    w = welt()
    lager = next(o for o in w.orte.values() if o.art == "lager")
    vorher = dict(lager.vorrat)
    alrik = w.bewohner[ALRIK]
    alrik.habe = {"holz": 9065.0, "nahrung": 20.0, "stein": 0.0, "werkzeug": 2.0}
    bauen.system_aufbewahren(w, None)
    assert alrik.habe == {"holz": 30.0, "nahrung": 20.0, "stein": 0.0, "werkzeug": 2.0}
    assert lager.vorrat["holz"] == round(vorher.get("holz", 0.0) + 9035, 3)
    (e,) = [e for e in w.neue_ereignisse if e.art == "aufbewahren"]
    assert e.text == "Alrik kann nicht mehr aufbewahren und bringt 9035 Holz ins Lager."
    assert any(m.art == "aufbewahren" for m in alrik.gedaechtnis)  # er weiß es
    alrik.habe["holz"] = 40.0  # am selben Tag wieder zu viel: still ins Lager
    bauen.system_aufbewahren(w, None)
    assert alrik.habe["holz"] == 30.0 and len([e for e in w.neue_ereignisse if e.art == "aufbewahren"]) == 1


def test_material_fuer_den_eigenen_bau_darf_man_tragen():
    w = welt()
    berta = w.bewohner[BERTA]
    berta.plan = {"bau": {"ort": 999, "stand": "läuft"}}
    berta.habe = {"holz": 60.0, "stein": 70.0, "nahrung": 40.0}
    bauen.system_aufbewahren(w, None)
    assert berta.habe == {"holz": 60.0, "stein": 60.0, "nahrung": 30.0}


def test_nehmen_nur_soviel_wie_platz_ist():
    w = welt()
    w.bewohner[ALRIK].habe = {"holz": 25.0}
    sim = morgens(w, {ALRIK: {"austausch": {"art": "nehmen", "ware": "holz", "menge": 20}}})
    sim.laufen(4)
    assert w.bewohner[ALRIK].habe["holz"] == 30.0
    assert "Alrik nimmt 5 Holz aus dem Lager." in [e.text for e in w.neue_ereignisse]
    w2 = welt()
    w2.bewohner[ALRIK].habe = {"holz": 30.0}
    sim = morgens(w2, {ALRIK: {"austausch": {"art": "nehmen", "ware": "holz", "menge": 20}}})
    sim.laufen(4)
    assert w2.bewohner[ALRIK].habe["holz"] == 30.0
    assert any("nicht mehr aufbewahren" in m.text for m in w2.bewohner[ALRIK].gedaechtnis)


def test_bauort_aus_einem_satz():
    """Testwelt 54644: „nördlich des Lagerfeuers“, „Südhang am Bach“ wurden still zum Lagerfeuer."""
    w = neue_welt(DEFAULTS["welt"])
    b = w.bewohner[BERTA]
    feuer = next(o for o in w.orte.values() if o.name == "Lagerfeuer")
    assert bauen.wo_finden(w, b, "Lagerfeuer") == ((feuer.x, feuer.y), "bei Lagerfeuer", True)
    (x, y), wo, erkannt = bauen.wo_finden(w, b, "nördlich des Lagerfeuers")
    assert erkannt and wo == "nördlich von Lagerfeuer" and x == feuer.x and y < feuer.y
    assert bauen.wo_finden(w, b, "Südhang am Bach") == ((b.x, b.y), "wo ich stand", False)


def test_bau_heisst_nicht_wie_ein_bewohner():
    """Welt 54644: Baustellen „Arnold“, „Hedwig“, „Jutta“ neben den Menschen gleichen Namens."""
    w = welt()
    b = w.bewohner[BERTA]
    alrik = w.bewohner[ALRIK].name
    nahe = (brunnen(w).x, brunnen(w).y)
    a = bauen.anlegen(w, b, bauen.KATALOG["haus"], alrik, nahe, [])
    assert a.name == f"Haus von {alrik}"
    c = bauen.anlegen(w, b, bauen.KATALOG["unterstand"], f"{alrik}s", nahe, [])
    assert c.name == f"Unterstand von {alrik}"


def test_fast_gleicher_name_baut_weiter():
    """Welt 54644: „Arnolds Haus“, „Arnold Haus“ und „Arnold“ wurden je eine eigene Baustelle."""
    w = welt()
    b = w.bewohner[BERTA]
    alrik = w.bewohner[ALRIK].name
    vorhaben, _ = bauen.aus_antwort(w, b, {"art": "haus", "name": f"{alrik}s Haus", "wo": "Brunnen", "fuer": "alle"})
    zahl = len(bauen.baustellen(w))
    for name in (f"{alrik} Haus", alrik, f"Haus von {alrik}"):
        weiter, grund = bauen.aus_antwort(w, b, {"art": "haus", "name": name, "wo": "Brunnen", "fuer": "alle"})
        assert weiter == vorhaben and not grund
    assert len(bauen.baustellen(w)) == zahl


def test_leere_baustelle_verfaellt_nach_20_tagen():
    w = welt()
    b = w.bewohner[BERTA]
    nahe = (brunnen(w).x, brunnen(w).y)
    leer = bauen.anlegen(w, b, bauen.KATALOG["haus"], "Heim", nahe, [])
    begonnen = bauen.anlegen(w, b, bauen.KATALOG["hütte"], "Hütte", nahe, [])
    begonnen.bau["fortschritt"] = 0.05
    w.tick = 19 * TAG
    bauen.system_verfall(w, None)
    assert leer.id in w.orte
    w.tick = 20 * TAG
    bauen.system_verfall(w, None)
    assert leer.id not in w.orte and begonnen.id in w.orte
    assert any(e.art == "bau" and e.text.startswith("Verfallen") and "Heim" in e.text for e in w.neue_ereignisse)
