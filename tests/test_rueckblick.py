import json
import time

from eden.config import DEFAULTS
from eden.gateway.anbieter import TestModell
from eden.gateway.gateway import Gateway
from eden.simulation import denken, gedaechtnis
from eden.simulation import rueckblick as rb
from eden.simulation.erschaffung import neue_welt
from eden.simulation.gespraeche import beziehung
from eden.simulation.modell import Erinnerung
from eden.simulation.schleife import Simulation, systeme_mit_ki

TAG = 24
ALRIK, BERTA = 17, 6

RUECKBLICK = {"rueckblick": "Das Lager wird leer, ich muss mehr sammeln.", "wichtigkeit": "8",
              "neues_ziel": "Genug Vorräte für den Winter anlegen.",
              "meinungen": [{"name": "Alrik", "zuneigung": "weniger", "vertrauen": "weniger",
                             "merken": "Hat mir nicht geholfen."}]}


def welt():
    return neue_welt(DEFAULTS["welt"])


def ki_welt(rueckblick=RUECKBLICK, warten_s=5.0):
    gesehen = []

    def antwort(a):
        gesehen.append(a)
        if a.zweck == "rueckblick":
            return rueckblick if isinstance(rueckblick, str) else json.dumps(rueckblick, ensure_ascii=False)
        return json.dumps({"arbeit": "keine", "gedanke": "Neuer Tag."}, ensure_ascii=False)

    modell = TestModell(antworten=antwort)
    config = {**DEFAULTS, "ki": {**DEFAULTS["ki"], "standard": "test", "warten_s": warten_s,
                                 "gespraeche_pro_tag": 0}}
    gateway = Gateway(config, anbieter={"test": modell})
    d = denken.Denken(gateway, config["ki"])
    w = welt()
    return w, Simulation(w, systeme_mit_ki(d)), d, gesehen


# --- Anfrage -------------------------------------------------------------------------------


def test_anfrage_enthaelt_tag_frueheres_ziel_und_meinungen():
    w = welt()
    b = w.bewohner[BERTA]
    gedaechtnis.merken(w, b, Erinnerung(tick=0, art="tod", text="Cedric ist gestorben.", wichtigkeit=8))
    gedaechtnis.merken(w, b, Erinnerung(tick=1, art="feld", text="Belanglos von früher.", wichtigkeit=2))
    w.tick = TAG + 21
    w.melde("beduerfnis", "Berta hungert.", (BERTA,))
    b.plan = {"tag": 1, "ziel": "Ein eigenes Feld bestellen."}
    b.beziehungen[str(ALRIK)] = {"zuneigung": 0.5, "vertrauen": 0.2, "notiz": "Hilfsbereit.", "gespraeche": 2}
    a = rb.rueckblick_anfrage(w, b)
    nutzer = a.nachrichten[1]["content"]
    assert a.zweck == "rueckblick" and a.bewohner == BERTA
    teil_heute, teil_frueher = nutzer.split("Was früher wichtig war:")
    assert "Berta hungert." in teil_heute and "Cedric ist gestorben." not in teil_heute
    assert "Cedric ist gestorben." in teil_frueher and "Belanglos" not in nutzer  # nur Wichtiges
    assert "Ein eigenes Feld bestellen." in nutzer
    assert '"neues_ziel": null, wenn du bei deinem Ziel bleibst' in nutzer
    # Alrik kam heute nicht vor: Berta weiß, wie sie zu ihm steht, ändert aber keine Meinung
    assert "- Alrik: er ist dir ans Herz gewachsen" in nutzer and "Hilfsbereit." in nutzer
    assert "Mit wem du heute zu tun hattest" not in nutzer and '"meinungen"' not in nutzer
    w.melde("geben", "Alrik gibt Berta 2 Holz.", (ALRIK, BERTA))
    nutzer = rb.rueckblick_anfrage(w, b).nachrichten[1]["content"]
    assert "Hilfsbereit." in nutzer and '"meinungen"' in nutzer and rb.personen_heute(w, b) == [ALRIK]


def test_meinung_nur_ueber_wen_heute_vorkam():
    w = welt()
    b = w.bewohner[BERTA]
    w.tick = TAG + 10
    cedric = next(x for x in w.bewohner.values() if x.name == "Cedric")
    gedaechtnis.merken(w, b, Erinnerung(tick=w.tick, art="gespraech", text="Cedric sprach mich an: „Hallo.“",
                                        wichtigkeit=4))
    assert rb.personen_heute(w, b) == [cedric.id]  # auch nur mit Namen genannt
    daten = {"rueckblick": "Ein Tag.", "meinungen": [{"name": "Alrik", "zuneigung": "weniger"},
                                                    {"name": "Cedric", "zuneigung": "mehr"}]}
    r = rb.rueckblick_pruefen(w, b, daten, rb.personen_heute(w, b))
    assert [m["id"] for m in r["meinungen"]] == [cedric.id]  # Alrik war heute nicht dabei


def test_tagesplan_fragt_nur_ohne_ziel_nach_einem_ziel():
    w = welt()
    b = w.bewohner[BERTA]
    assert '"ziel"' in denken.tagesplan_anfrage(w, b).nachrichten[1]["content"]
    b.plan = {"ziel": "Ein eigenes Feld bestellen."}
    assert '"ziel"' not in denken.tagesplan_anfrage(w, b).nachrichten[1]["content"]
    plan = denken.plan_pruefen(w, b, {"arbeit": "keine", "ziel": "Etwas ganz anderes."}, 1)
    assert plan["ziel"] == "Ein eigenes Feld bestellen."  # nur der Rückblick ändert es


# --- Antwort prüfen ------------------------------------------------------------------------


def test_pruefen_und_anwenden():
    w = welt()
    b = w.bewohner[BERTA]
    b.plan = {"ziel": "Überleben."}
    r = rb.rueckblick_pruefen(w, b, {**RUECKBLICK, "meinungen": [
        *RUECKBLICK["meinungen"], {"name": "Alrik", "zuneigung": "mehr"},  # doppelt → weg
        {"name": "Niemand"}, "Unsinn", {"name": "Berta", "zuneigung": "mehr"}]})  # unbekannt, kaputt, selbst
    assert r["wichtigkeit"] == 8 and len(r["meinungen"]) == 1
    rb.anwenden(w, b, r)
    assert b.plan["ziel"] == "Genug Vorräte für den Winter anlegen."
    assert [(e.art, e.wichtigkeit) for e in b.gedaechtnis[-2:]] == [("rueckblick", 8), ("ziel", 6)]
    ziel = [e for e in w.neue_ereignisse if e.art == "ziel"]
    assert len(ziel) == 1 and ziel[0].daten["vorher"] == "Überleben." and ziel[0].beteiligte == (BERTA,)
    m = beziehung(b, ALRIK)
    assert m["zuneigung"] == -0.05 and m["vertrauen"] == -0.05 and m["notiz"] == "Hat mir nicht geholfen."
    assert m["gespraeche"] == 0  # Nachdenken ist kein Gespräch
    (e,) = [e for e in w.neue_ereignisse if e.art == "meinung"]  # für die Zuschauer …
    assert e.beteiligte == (BERTA, ALRIK) and "Alrik" in e.text
    assert e.daten["beziehung"] == [{"von": BERTA, "von_name": "Berta", "ueber": ALRIK, "ueber_name": "Alrik",
                                     "zuneigung": -0.05, "vertrauen": -0.05}]
    assert not any(x.art == "meinung" for x in w.bewohner[ALRIK].gedaechtnis + b.gedaechtnis)  # … nicht erlebt


def test_nur_gemerkter_satz_ohne_aenderung_meldet_nichts():
    w = welt()
    b = w.bewohner[BERTA]
    rb.anwenden(w, b, rb.rueckblick_pruefen(w, b, {**RUECKBLICK, "meinungen": [
        {"name": "Alrik", "merken": "Ist still."}]}))
    assert beziehung(b, ALRIK)["notiz"] == "Ist still."
    assert not [e for e in w.neue_ereignisse if e.art == "meinung"]


def test_gleiches_ziel_kein_ereignis_und_unbrauchbares():
    w = welt()
    b = w.bewohner[BERTA]
    b.plan = {"ziel": "Genug Vorräte für den Winter anlegen"}
    rb.anwenden(w, b, rb.rueckblick_pruefen(w, b, {**RUECKBLICK, "meinungen": "keine"}))
    assert not [e for e in w.neue_ereignisse if e.art == "ziel"]  # nur Satzzeichen anders
    for bleibt in (None, "null", "gleich", "Nein."):
        assert rb.rueckblick_pruefen(w, b, {"rueckblick": "Ruhig.", "neues_ziel": bleibt})["ziel"] == ""
    assert rb.rueckblick_pruefen(w, b, {"neues_ziel": "x"}) is None  # ohne Rückblick
    assert rb.rueckblick_pruefen(w, b, None) is None
    r = rb.rueckblick_pruefen(w, b, {"rueckblick": "Ruhig.", "wichtigkeit": "sehr"})
    assert r["wichtigkeit"] == 5 and r["ziel"] == "" and r["meinungen"] == []


# --- Ablauf --------------------------------------------------------------------------------


def test_abends_rueckblick_morgens_neues_ziel_im_plan():
    w, sim, _, gesehen = ki_welt()
    sim.laufen(22)  # bis 21 Uhr eingereicht
    time.sleep(0.05)
    sim.laufen(TAG - 22 + 6)  # nächster Morgen 5 Uhr
    lebende = [b for b in w.bewohner.values() if b.lebendig]
    assert all(b.plan.get("ziel") == RUECKBLICK["neues_ziel"] for b in lebende)
    assert len([e for e in w.neue_ereignisse if e.art == "ziel"]) == len(lebende)
    assert sum(a.zweck == "rueckblick" for a in gesehen) == len(lebende)
    plaene_tag2 = [a for a in gesehen if a.zweck == "tagesplan" and a.tick == TAG + 5]
    assert plaene_tag2 and all(RUECKBLICK["neues_ziel"] in a.nachrichten[1]["content"] for a in plaene_tag2)
    b = w.bewohner[BERTA]
    assert any(e.art == "rueckblick" for e in b.gedaechtnis)


def test_kaputte_antwort_aendert_nichts():
    w, sim, d, _ = ki_welt(rueckblick="kein JSON")
    sim.laufen(TAG + 6)
    d.abwarten()
    assert not [e for e in w.neue_ereignisse if e.art == "ziel"]
    assert not any(e.art == "rueckblick" for b in w.bewohner.values() for e in b.gedaechtnis)


def test_leitsatz_und_keine_vorgaben_im_prompt():
    from eden.config import DEFAULTS
    from eden.simulation import denken

    w = welt()
    b = w.bewohner[BERTA]
    leitsatz = DEFAULTS["ki"]["leitsatz"]
    anfragen = [denken.tagesplan_anfrage(w, b, leitsatz), rb.rueckblick_anfrage(w, b, leitsatz)]
    for a in anfragen:
        assert leitsatz in a.nachrichten[0]["content"]
        text = a.nachrichten[1]["content"]
        assert "anders?" not in text and "bodenständig" not in a.nachrichten[0]["content"]
    assert "sonst null" in anfragen[0].nachrichten[1]["content"]  # Ziel ist freiwillig
    assert "Überlebe" not in denken.tagesplan_anfrage(w, b, "").nachrichten[0]["content"]
    assert rb.ZUNEIGUNG_SCHRITT["mehr"] == -rb.ZUNEIGUNG_SCHRITT["weniger"]
    assert rb.ziel_aus({"ziel": None}) == rb.ziel_aus({"ziel": "null"}) == ""


def test_ki_waehlt_was_sie_behaelt():
    w = welt()
    b = w.bewohner[BERTA]
    w.aufzeichnungen["behalten_ab"] = 0
    w.tick = TAG + 10
    w.melde("geben", "Alrik gibt Berta 2 Holz.", (ALRIK, BERTA))
    gedaechtnis.merken(w, b, Erinnerung(tick=w.tick, art="gedanke", text="Ich dachte: „Egal.“", wichtigkeit=3))
    w.tick = TAG + 21
    heute = rb.heute_liste(w, b)
    nutzer = rb.rueckblick_anfrage(w, b).nachrichten[1]["content"]
    assert "1. (heute, vormittags) Alrik gibt Berta 2 Holz." in nutzer and '"behalten"' in nutzer
    r = rb.rueckblick_pruefen(w, b, {"rueckblick": "Ein Tag.", "behalten": [{"nr": 1, "wichtigkeit": 8},
                                                                              {"nr": 99}]}, None, len(heute))
    assert r["behalten"] == [(0, 8)]
    rb.anwenden(w, b, r, heute, w.tick)
    w.tick = 2 * TAG + 5
    texte = [e.text for e in gedaechtnis.auswaehlen(w, b, anzahl=10)]
    assert "Alrik gibt Berta 2 Holz." in texte and "Ich dachte: „Egal.“" not in texte
    behalten = next(e for e in b.gedaechtnis if e.art == gedaechtnis.BEHALTEN)
    assert behalten.wichtigkeit == 8 and behalten.tick == TAG + 10 and behalten.beteiligte == (ALRIK, BERTA)


def test_ohne_angabe_bleibt_alles():
    w = welt()
    b = w.bewohner[BERTA]
    w.aufzeichnungen["behalten_ab"] = 0
    w.tick = TAG + 10
    w.melde("geben", "Alrik gibt Berta 2 Holz.", (ALRIK, BERTA))
    w.tick = TAG + 21
    heute = rb.heute_liste(w, b)
    r = rb.rueckblick_pruefen(w, b, {"rueckblick": "Ein Tag."}, None, len(heute))
    assert r["behalten"] is None
    rb.anwenden(w, b, r, heute, w.tick)
    assert sum(e.art == gedaechtnis.BEHALTEN for e in b.gedaechtnis) == len(heute)


def test_meinungen_verblassen_langsam_zur_mitte():
    w = welt()
    b = w.bewohner[BERTA]
    b.beziehungen = {str(ALRIK): {"zuneigung": -1.0, "vertrauen": 0.003, "notiz": "", "gespraeche": 1},
                     "1": {"zuneigung": 0.5, "vertrauen": 0.0, "notiz": "", "gespraeche": 1}}
    w.tick = 5  # nicht Tagesbeginn: nichts
    rb.system_verblassen(w)
    assert b.beziehungen[str(ALRIK)]["zuneigung"] == -1.0
    w.tick = TAG
    rb.system_verblassen(w)
    assert b.beziehungen[str(ALRIK)] == {"zuneigung": -0.995, "vertrauen": 0.0, "notiz": "", "gespraeche": 1}
    assert b.beziehungen["1"]["zuneigung"] == 0.495 and b.beziehungen["1"]["vertrauen"] == 0.0
    for tag in range(2, 202):
        w.tick = tag * TAG
        rb.system_verblassen(w)
    assert b.beziehungen[str(ALRIK)]["zuneigung"] == 0.0  # nach 200 Tagen ohne Anlass vergessen
