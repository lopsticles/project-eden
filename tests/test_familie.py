"""Phase 8.2: Partnerschaft."""

import json
from pathlib import Path

from eden.config import DEFAULTS
from eden.gateway.anbieter import TestModell
from eden.gateway.gateway import Gateway
from eden.simulation import denken, familie, kalender
from eden.simulation.erschaffung import neue_welt
from eden.simulation.schleife import Simulation, systeme_mit_ki
from eden.speicher import laden, speichern

BERTA, ALRIK, CEDRIC = 6, 17, 1


def ki_welt(je_bewohner, annehmen=True, nur=None):
    def antwort(a):
        if a.zweck == "tagesplan":
            return {"tun": "nichts", "von": 7, "bis": 21, "essen": "normal", **je_bewohner.get(a.bewohner, {})}
        if a.zweck == "partnerschaft":
            return {"annehmen": annehmen, "sagen": "Ja, gern." if annehmen else "Nein."}
        return {}

    modell = TestModell(antworten=lambda a: json.dumps(antwort(a), ensure_ascii=False))
    config = {**DEFAULTS, "ki": {**DEFAULTS["ki"], "standard": "regeln" if nur else "test",
                                 "warten_s": 2.0, "gespraeche_pro_tag": 0, "anlaesse_pro_tag": 0}}
    gateway = Gateway(config, anbieter={"test": modell})
    d = denken.Denken(gateway, config["ki"])
    w = neue_welt(DEFAULTS["welt"])
    for i in nur or []:
        w.bewohner[i].modell = "test"
    return w, Simulation(w, systeme_mit_ki(d)), gateway, modell


def vorschlag(wen="Alrik", art="vorschlagen"):
    return {BERTA: {"partnerschaft": {"art": art, "wen": wen}}}


def ereignisse(w):
    return [e for e in w.neue_ereignisse if e.art == "partnerschaft"]


def test_pruefen():
    w = neue_welt(DEFAULTS["welt"])
    b = w.bewohner[BERTA]
    assert familie.pruefen(w, b, None) == (None, "")
    assert familie.pruefen(w, b, {"art": "null"}) == (None, "")
    v, grund = familie.pruefen(w, b, {"art": "Antrag", "wen": "alrik"})
    assert grund == "" and v == {"art": "vorschlagen", "wen": ALRIK, "stand": "offen"}
    assert "nicht tun" in familie.pruefen(w, b, {"art": "heiraten", "wen": "Alrik"})[1]
    assert "gibt es nicht" in familie.pruefen(w, b, {"art": "vorschlagen", "wen": "Berta"})[1]  # nicht sich selbst
    assert "nicht zusammen" in familie.pruefen(w, b, {"art": "beenden", "wen": "Alrik"})[1]
    b.familie["partner"] = [ALRIK]
    assert "schon zusammen" in familie.pruefen(w, b, {"art": "vorschlagen", "wen": "Alrik"})[1]
    assert familie.pruefen(w, b, {"art": "trennen", "wen": "Alrik"})[0]["art"] == "beenden"
    w.bewohner[CEDRIC].geburtstick = w.tick - 10 * kalender.ticks_pro_lebensjahr(w.ticks_pro_tag, w.lebensjahre)
    assert "zu jung" in familie.pruefen(w, b, {"art": "vorschlagen", "wen": "Cedric"})[1]


def test_prompt_zeigt_partnerschaft_und_angebot():
    w = neue_welt(DEFAULTS["welt"])
    b = w.bewohner[BERTA]
    nutzer = denken.tagesplan_anfrage(w, b).nachrichten[1]["content"]
    # frische Welt: alle sind einander gleichgültig – kein Angebot, kein Feld
    assert "eine Partnerschaft vorschlagen" not in nutzer and familie.FELD_TEXT not in nutzer
    b.beziehungen[str(ALRIK)] = {"zuneigung": 0.15, "vertrauen": 0.0, "notiz": "", "gespraeche": 2}
    nutzer = denken.tagesplan_anfrage(w, b).nachrichten[1]["content"]
    assert "jemandem, den du magst, eine Partnerschaft vorschlagen" in nutzer and familie.FELD_TEXT in nutzer
    assert "Du lebst in einer Partnerschaft" not in nutzer
    b.familie["partner"] = [ALRIK]
    nutzer = denken.tagesplan_anfrage(w, b).nachrichten[1]["content"]
    assert "Du lebst in einer Partnerschaft mit Alrik." in nutzer
    assert "deine Partnerschaft beenden" in nutzer and "den du magst" not in nutzer  # Alrik ist schon Partner
    b.geburtstick = w.tick - 10 * kalender.ticks_pro_lebensjahr(w.ticks_pro_tag, w.lebensjahre)  # 10 Jahre
    nutzer = denken.tagesplan_anfrage(w, b).nachrichten[1]["content"]
    assert familie.FELD_TEXT not in nutzer and "eine Partnerschaft vorschlagen" not in nutzer


def test_vorschlag_angenommen_gespeichert_und_beendet(tmp_path: Path):
    w, sim, gw, modell = ki_welt(vorschlag())
    sim.laufen(14)  # bis 13 Uhr: aufsuchen und fragen
    gw.schliessen()
    (anfrage,) = [a for a in modell.aufrufe if a.zweck == "partnerschaft"]
    text = anfrage.nachrichten[1]["content"]
    assert anfrage.bewohner == ALRIK and "Berta schlägt dir vor" in text
    assert "noch keine besondere Meinung" in text and "bisher noch nie" in text and "jederzeit" in text
    berta, alrik = w.bewohner[BERTA], w.bewohner[ALRIK]
    assert familie.partner(berta) == [ALRIK] and familie.partner(alrik) == [BERTA]
    (e,) = ereignisse(w)
    assert e.daten["stand"] == "angenommen" and "gehen eine Partnerschaft ein. Alrik: „Ja, gern.“" in e.text
    assert any(m.art == "partnerschaft" and m.wichtigkeit == 6 for m in alrik.gedaechtnis)
    speichern(w, tmp_path / "w.db")
    geladen = laden(tmp_path / "w.db")
    assert geladen.bewohner[BERTA].familie == {"partner": [ALRIK]}

    v, _ = familie.pruefen(w, alrik, {"art": "beenden", "wen": "Berta"})
    familie.beenden(w, alrik, v)
    assert berta.familie == {} and alrik.familie == {}
    assert ereignisse(w)[-1].daten["stand"] == "beendet" and "Alrik beendet" in ereignisse(w)[-1].text


def test_vorschlag_abgelehnt_und_ohne_ki():
    w, sim, gw, _ = ki_welt(vorschlag(), annehmen=False)
    sim.laufen(14)
    gw.schliessen()
    assert w.bewohner[BERTA].familie == {} and ereignisse(w)[0].daten["stand"] == "abgelehnt"

    w, sim, gw, modell = ki_welt(vorschlag(), nur=[BERTA])  # Alrik lebt nach Regeln
    sim.laufen(14)
    gw.schliessen()
    assert not any(a.zweck == "partnerschaft" for a in modell.aufrufe)
    assert w.bewohner[BERTA].familie == {} and ereignisse(w)[0].daten["stand"] == "abgelehnt"


def test_ohne_zuneigung_nicht_angeboten_aber_nicht_verboten():
    w = neue_welt(DEFAULTS["welt"])
    b = w.bewohner[BERTA]
    assert familie.gemocht(w, b) == [] and familie.angebot_text(w, b) == ""
    v, grund = familie.pruefen(w, b, {"art": "vorschlagen", "wen": "Alrik"})  # die Welt verbietet es nicht
    assert grund == "" and v["wen"] == ALRIK
    b.beziehungen[str(ALRIK)] = {"zuneigung": 0.1, "vertrauen": 0.0, "notiz": "", "gespraeche": 1}
    assert familie.gemocht(w, b) == []  # „gleichgültig“ reicht nicht
    b.beziehungen[str(ALRIK)]["zuneigung"] = 0.11
    assert [x.id for x in familie.gemocht(w, b)] == [ALRIK]


def test_mehrere_partner_regelt_die_welt_nicht():
    w = neue_welt(DEFAULTS["welt"])
    b = w.bewohner[BERTA]
    b.familie["partner"] = [ALRIK]
    w.bewohner[ALRIK].familie["partner"] = [BERTA]
    v, grund = familie.pruefen(w, b, {"art": "vorschlagen", "wen": "Cedric"})
    assert grund == "" and v["wen"] == CEDRIC


def test_antrag_nennt_bestehende_partner_des_antragstellers():
    w = neue_welt(DEFAULTS["welt"])
    berta, alrik, cedric = w.bewohner[BERTA], w.bewohner[ALRIK], w.bewohner[CEDRIC]
    nutzer = familie.antrag_anfrage(w, berta, cedric).nachrichten[1]["content"]
    assert "bereits in einer Partnerschaft" not in nutzer
    berta.familie["partner"] = [ALRIK]
    alrik.familie["partner"] = [BERTA]
    nutzer = familie.antrag_anfrage(w, berta, cedric).nachrichten[1]["content"]
    assert "Berta lebt bereits in einer Partnerschaft mit Alrik." in nutzer
    alrik.lebendig = False  # Verstorbene zählen nicht
    nutzer = familie.antrag_anfrage(w, berta, cedric).nachrichten[1]["content"]
    assert "bereits in einer Partnerschaft" not in nutzer
