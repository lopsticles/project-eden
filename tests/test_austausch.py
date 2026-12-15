"""Phase 6.2: Besitz und Austausch."""

import json
from pathlib import Path

from eden.config import DEFAULTS
from eden.gateway.anbieter import TestModell
from eden.gateway.gateway import Gateway
from eden.simulation import austausch, bauen, denken
from eden.simulation.erschaffung import neue_welt
from eden.simulation.schleife import Simulation, systeme_mit_ki
from eden.speicher import laden, speichern

BERTA, ALRIK, CEDRIC = 6, 17, 1


def ki_welt(antwort, nur=None):
    modell = TestModell(antworten=lambda a: json.dumps(antwort(a), ensure_ascii=False))
    config = {**DEFAULTS, "ki": {**DEFAULTS["ki"], "standard": "regeln" if nur else "test",
                                 "warten_s": 2.0, "gespraeche_pro_tag": 0, "anlaesse_pro_tag": 0}}
    gateway = Gateway(config, anbieter={"test": modell})
    d = denken.Denken(gateway, config["ki"])
    w = neue_welt(DEFAULTS["welt"])
    for i in nur or []:
        w.bewohner[i].modell = "test"
    return w, Simulation(w, systeme_mit_ki(d)), gateway, modell


def plaene(je_bewohner, tausch=None):
    """Tagesplan je Bewohner-ID (sonst: nichts tun); `tausch(anfrage)` beantwortet Tauschangebote."""
    def antwort(a):
        if a.zweck == "tagesplan":
            return {"tun": "nichts", "von": 7, "bis": 21, "essen": "normal", **je_bewohner.get(a.bewohner, {})}
        if a.zweck == "tausch":
            return tausch(a) if tausch else {"annehmen": False}
        return {}
    return antwort


def lager(w):
    return next(o for o in w.orte.values() if o.art == "lager")


def test_pruefen():
    w = neue_welt(DEFAULTS["welt"])
    b = w.bewohner[BERTA]
    a, grund = austausch.pruefen(w, b, {"art": "stehlen", "ware": "Essen", "menge": "3,5", "wen": "Alrik"})
    assert grund == "" and a == {"art": "nehmen", "ware": "nahrung", "menge": 3.5, "wen": ALRIK,
                                 "heimlich": True, "stand": "offen"}
    assert austausch.pruefen(w, b, None) == (None, "")
    assert austausch.pruefen(w, b, {"art": "null"}) == (None, "")
    assert "kein Austausch" in austausch.pruefen(w, b, {"art": "zaubern", "ware": "holz", "menge": 1})[1]
    assert "an wen" in austausch.pruefen(w, b, {"art": "geben", "ware": "holz", "menge": 1})[1]
    assert "wofür" in austausch.pruefen(w, b, {"art": "tauschen", "ware": "holz", "menge": 1, "wen": "Alrik"})[1]
    assert "gibt es nicht" in austausch.pruefen(w, b, {"art": "geben", "ware": "holz", "menge": 1, "wen": "Zeus"})[1]
    a, _ = austausch.pruefen(w, b, {"art": "nehmen", "ware": "holz", "menge": 2, "wen": "Lager", "heimlich": True})
    assert a["wen"] is None and a["heimlich"]


def test_aus_dem_lager_nehmen_und_ablegen():
    w, sim, gw, _ = ki_welt(plaene({BERTA: {"austausch": {"art": "nehmen", "ware": "holz", "menge": 30}},
                                   ALRIK: {"austausch": {"art": "ablegen", "ware": "stein", "menge": 5}}}))
    w.bewohner[ALRIK].habe = {"stein": 3.0}
    vorher = dict(lager(w).vorrat)
    sim.laufen(10)
    gw.schliessen()
    berta, alrik = w.bewohner[BERTA], w.bewohner[ALRIK]
    assert berta.habe == {"holz": 30.0} and lager(w).vorrat["holz"] == vorher["holz"] - 30
    assert alrik.habe == {"stein": 0.0} and lager(w).vorrat["stein"] == vorher.get("stein", 0) + 3
    arten = [e.art for e in w.neue_ereignisse]
    assert "nehmen" in arten and "ablegen" in arten
    assert berta.plan["austausch"]["stand"] == "erledigt"
    assert any(e.art == "gesehen" and "Berta nimmt 30 Holz" in e.text
               for b in w.bewohner.values() for e in b.gedaechtnis)  # andere waren am Lager


def test_rest_im_lager_wird_abgerundet_nicht_ins_minus():
    """0,88 Stein im Lager: Wer 5 nimmt, bekommt 0,8 – das Lager geht nicht auf −0,02 (Live-Welt Tag 124)."""
    w, sim, gw, _ = ki_welt(plaene({BERTA: {"austausch": {"art": "nehmen", "ware": "stein", "menge": 5}},
                                   ALRIK: {"austausch": {"art": "ablegen", "ware": "holz", "menge": 5}}}))
    lager(w).vorrat["stein"] = 0.88
    w.bewohner[BERTA].habe, w.bewohner[ALRIK].habe = {}, {"holz": 0.88}
    vorher_holz = lager(w).vorrat.get("holz", 0.0)
    sim.laufen(10)
    gw.schliessen()
    assert w.bewohner[BERTA].habe == {"stein": 0.8}
    assert abs(lager(w).vorrat["stein"] - 0.08) < 1e-9
    assert abs(w.bewohner[ALRIK].habe["holz"] - 0.08) < 1e-9
    assert abs(lager(w).vorrat["holz"] - vorher_holz - 0.8) < 1e-9


def test_abgerundet():
    assert [bauen.abgerundet(x) for x in (0.88, 0.95, 2.3, 0.7, 0.04, 30.0)] == [0.8, 0.9, 2.3, 0.7, 0.0, 30.0]


def test_heimlich_nehmen_sieht_nur_wer_ganz_nah_ist():
    w, sim, gw, _ = ki_welt(plaene({}))
    sim.laufen(10)
    berta, alrik, cedric = w.bewohner[BERTA], w.bewohner[ALRIK], w.bewohner[CEDRIC]
    alrik.habe = {"nahrung": 5.0}
    berta.plan["austausch"], _ = austausch.pruefen(w, berta, {"art": "nehmen", "ware": "nahrung", "menge": 2,
                                                              "wen": "Alrik", "heimlich": True})
    for b in w.bewohner.values():  # alle anderen weit weg, Alrik hält ein Nickerchen
        b.x, b.y = 5.5 + b.id * 2.0, 10.5 if b.id in (BERTA, ALRIK, CEDRIC) else 20.5
    alrik.taetigkeit = "schlafen"
    berta.x, berta.y = alrik.x + 1, alrik.y
    cedric.x, cedric.y = alrik.x + 2, alrik.y  # Cedric steht direkt daneben
    sim.laufen(1)
    gw.schliessen()
    (e,) = [e for e in w.neue_ereignisse if e.art == "heimlich"]
    assert e.text == "Berta nimmt heimlich 2 Nahrung von Alrik." and e.beteiligte == (BERTA, ALRIK)
    assert w.bewohner[BERTA].habe["nahrung"] == 2 and alrik.habe["nahrung"] == 3
    assert any(m.art == "heimlich" for m in w.bewohner[BERTA].gedaechtnis)  # sie weiß es
    assert not any("heimlich" in m.text for m in alrik.gedaechtnis)  # er schlief, weiß nichts
    assert any(m.art == "gesehen" and "heimlich" in m.text for m in cedric.gedaechtnis)
    assert sum(any("heimlich" in m.text for m in b.gedaechtnis) for b in w.bewohner.values()) == 2


def test_geben_und_anlass_beim_beschenkten():
    def antwort(a):
        if a.zweck == "tagesplan" and a.bewohner == BERTA:
            return {"tun": "nichts", "austausch": {"art": "schenken", "ware": "holz", "menge": 4, "wen": "Alrik"}}
        return {}
    modell = TestModell(antworten=lambda a: json.dumps(antwort(a)))
    config = {**DEFAULTS, "ki": {**DEFAULTS["ki"], "standard": "test", "warten_s": 2.0, "gespraeche_pro_tag": 0}}
    gw = Gateway(config, anbieter={"test": modell})
    w = neue_welt(DEFAULTS["welt"])
    sim = Simulation(w, systeme_mit_ki(denken.Denken(gw, config["ki"])))
    w.bewohner[BERTA].habe = {"holz": 10.0}
    sim.laufen(12)
    gw.schliessen()
    assert w.bewohner[BERTA].habe["holz"] == 6 and w.bewohner[ALRIK].habe["holz"] == 4
    assert any(e.art == "geben" and e.text == "Berta gibt Alrik 4 Holz." for e in w.neue_ereignisse)
    anlaesse = [a for a in modell.aufrufe if a.zweck == "anlass"]
    assert ALRIK in {a.bewohner for a in anlaesse} and BERTA not in {a.bewohner for a in anlaesse}


def tausch_plan():
    return {BERTA: {"austausch": {"art": "tauschen", "ware": "holz", "menge": 5, "wen": "Alrik",
                                  "will_ware": "nahrung", "will_menge": 2}}}


def test_tausch_angenommen():
    w, sim, gw, modell = ki_welt(plaene(tausch_plan(), tausch=lambda a: {"annehmen": True, "sagen": "Gern."}))
    w.bewohner[BERTA].habe, w.bewohner[ALRIK].habe = {"holz": 5.0}, {"nahrung": 3.0}
    sim.laufen(12)
    gw.schliessen()
    (anfrage,) = [a for a in modell.aufrufe if a.zweck == "tausch"]
    assert anfrage.bewohner == ALRIK and "Berta bietet dir 5 Holz an" in anfrage.nachrichten[1]["content"]
    assert w.bewohner[BERTA].habe == {"holz": 0.0, "nahrung": 2.0}
    assert w.bewohner[ALRIK].habe == {"nahrung": 1.0, "holz": 5.0}
    (e,) = [e for e in w.neue_ereignisse if e.art == "tausch"]
    assert e.daten["angenommen"] and "tauschen: 5 Holz gegen 2 Nahrung. Alrik: „Gern.“" in e.text


def test_tausch_abgelehnt_und_ohne_ki():
    w, sim, gw, _ = ki_welt(plaene(tausch_plan()))
    w.bewohner[BERTA].habe, w.bewohner[ALRIK].habe = {"holz": 5.0}, {"nahrung": 3.0}
    sim.laufen(12)
    gw.schliessen()
    assert w.bewohner[BERTA].habe == {"holz": 5.0} and w.bewohner[ALRIK].habe == {"nahrung": 3.0}
    assert any(e.art == "tausch" and "lehnt den Tausch" in e.text for e in w.neue_ereignisse)

    w, sim, gw, modell = ki_welt(plaene(tausch_plan()), nur=[BERTA])  # Alrik lebt nach Regeln
    w.bewohner[BERTA].habe, w.bewohner[ALRIK].habe = {"holz": 5.0}, {"nahrung": 3.0}
    sim.laufen(12)
    gw.schliessen()
    assert not any(a.zweck == "tausch" for a in modell.aufrufe)
    assert w.bewohner[BERTA].plan["austausch"]["stand"] == "abgelehnt"


def test_eigenes_essen_und_ertrag_behalten():
    w, sim, gw, _ = ki_welt(plaene({BERTA: {"tun": "holzen", "ertrag": "behalten", "von": 7, "bis": 21}}))
    berta = w.bewohner[BERTA]
    berta.habe = {"nahrung": 2.0}
    holz = lager(w).vorrat["holz"]
    sim.laufen(9)
    berta.beduerfnisse["saettigung"] = 20.0
    nahrung = lager(w).vorrat["nahrung"]
    sim.laufen(1)
    assert berta.habe["nahrung"] < 2 and berta.beduerfnisse["saettigung"] > 20
    assert lager(w).vorrat["nahrung"] >= nahrung - 1  # nicht aus dem Lager (andere essen evtl.)
    sim.laufen(6)
    gw.schliessen()
    assert berta.habe.get("holz", 0) > 5 and berta.plan["ertrag"] == "behalten"
    assert lager(w).vorrat["holz"] >= holz  # ihr Holz ging nicht ins Lager


def test_habe_wird_gespeichert(tmp_path: Path):
    w = neue_welt(DEFAULTS["welt"])
    w.bewohner[BERTA].habe = {"nahrung": 2.5}
    speichern(w, tmp_path / "w.db")
    assert laden(tmp_path / "w.db").bewohner[BERTA].habe == {"nahrung": 2.5}


def test_verteilen_an_mehrere():
    w, sim, gw, _ = ki_welt(plaene({BERTA: {"austausch": {"art": "austeilen", "ware": "nahrung", "menge": 2,
                                                         "wen": "Alrik und Cedric"}}}), nur=[BERTA])
    berta = w.bewohner[BERTA]
    berta.habe = {"nahrung": 5.0}
    a, grund = austausch.pruefen(w, berta, {"art": "verteilen", "ware": "nahrung", "menge": 2, "wen": "alle"})
    assert grund == "" and len(a["offen_an"]) == 19
    assert "habe aber selbst nur" in austausch.pruefen(w, berta, {"art": "verteilen", "ware": "holz",
                                                                  "menge": 2, "wen": "alle"})[1]
    sim.laufen(20)
    gw.schliessen()
    assert w.bewohner[ALRIK].habe.get("nahrung", 0) >= 2 and w.bewohner[CEDRIC].habe.get("nahrung", 0) >= 2
    gaben = [e.text for e in w.neue_ereignisse if e.art == "geben"]
    assert "Berta gibt Alrik 2 Nahrung." in gaben and "Berta gibt Cedric 2 Nahrung." in gaben


def test_vermerk_beim_nehmen_steht_im_lagerbuch():
    from eden.simulation import lagerbuch
    w = neue_welt(DEFAULTS["welt"])
    b = w.bewohner[BERTA]
    a, _ = austausch.pruefen(w, b, {"art": "nehmen", "ware": "holz", "menge": 2, "wofuer": " „für mein Haus“ "})
    assert a["wofuer"] == "für mein Haus"
    a2, _ = austausch.pruefen(w, b, {"art": "nehmen", "ware": "holz", "menge": 2, "wofuer": "null"})
    assert "wofuer" not in a2
    a3, _ = austausch.pruefen(w, b, {"art": "nehmen", "ware": "holz", "menge": 2, "heimlich": True,
                                     "wofuer": "für mich"})
    assert "wofuer" not in a3  # heimlich steht nichts im Buch
    assert len(austausch.wofuer_aus("x" * 80)) == austausch.WOFUER_MAX
    austausch.ausfuehren(w, b, a, None, lager(w))
    text = lagerbuch.seit_text(w, 0)
    assert "Berta −2 (genommen, Vermerk: „für mein Haus“)" in text
    assert any(e.art == "nehmen" and "„für mein Haus“" in e.text for e in w.neue_ereignisse)
    assert "offen nimmst" in lagerbuch.AUTOMATISCH
