"""Phase 6.1: freies Handeln und Anlässe."""

import json
import math

from eden.config import DEFAULTS
from eden.gateway.anbieter import TestModell
from eden.gateway.gateway import Gateway
from eden.simulation import denken, handlungen
from eden.simulation.erschaffung import neue_welt
from eden.simulation.schleife import Simulation, systeme_mit_ki

TAG = 24
BERTA, ALRIK = 6, 17


def ki_welt(antwort, pro_tag=2):
    modell = TestModell(antworten=lambda a: json.dumps(antwort(a), ensure_ascii=False))
    config = {**DEFAULTS, "ki": {**DEFAULTS["ki"], "standard": "test", "warten_s": 2.0,
                                 "gespraeche_pro_tag": 0, "anlaesse_pro_tag": pro_tag}}
    gateway = Gateway(config, anbieter={"test": modell})
    d = denken.Denken(gateway, config["ki"])
    w = neue_welt(DEFAULTS["welt"])
    return w, Simulation(w, systeme_mit_ki(d)), gateway, modell


def plan(**handlung):
    def antwort(a):
        if a.zweck == "tagesplan":
            return {"gedanke": "Los.", "vorhaben": "Mal etwas anderes.", "essen": "normal", **handlung}
        return {}
    return antwort


def ort(w, name):
    return next(o for o in w.orte.values() if o.name == name)


def test_angebot_und_felder():
    w = neue_welt(DEFAULTS["welt"])
    text = handlungen.angebot_text(w)
    for teil in ("- säen:", "- gehen:", "Brunnen", "- aufsuchen:", "- umherstreifen:", "- ausruhen:", "- nichts:"):
        assert teil in text
    assert '"von": Stunde' in handlungen.felder_text(w) and '"von"' not in handlungen.felder_text(w, False)


def test_pruefen_lehnt_unmoegliches_mit_grund_ab():
    w = neue_welt(DEFAULTS["welt"])
    b = w.bewohner[BERTA]
    assert handlungen.pruefen(w, b, {"tun": "ernten"})["abgelehnt"].endswith("geht heute nicht.")  # Frühling
    assert "Burg" in handlungen.pruefen(w, b, {"tun": "gehen", "wo": "Burg"})["abgelehnt"]
    assert handlungen.pruefen(w, b, {"tun": "aufsuchen", "wen": "Niemand"})["abgelehnt"]
    h = handlungen.pruefen(w, b, {"tun": "gehen", "wo": "brunnen", "von": 18, "bis": 9})
    assert h["tun"] == "gehen" and h["wo"] == ort(w, "Brunnen").id and h["von"] is None  # von ≥ bis → weg
    assert handlungen.pruefen(w, b, {"tun": None})["arbeit"] is None  # keine Angabe → Regeln
    assert handlungen.pruefen(w, b, {"tun": "spazieren", "von": 3, "bis": 30})[
        "tun"] == "umherstreifen"
    assert handlungen.pruefen(w, b, {"tun": "nichts", "von": 3, "bis": 30})["von"] == 7


def test_gehen_und_dort_bleiben_zur_gewaehlten_zeit():
    w, sim, gw, _ = ki_welt(plan(tun="gehen", wo="Brunnen", von=8, bis=12))
    sim.laufen(11)  # bis 11 Uhr
    brunnen = ort(w, "Brunnen")
    da = [b for b in w.bewohner.values() if b.taetigkeit == "verweilen"]
    assert len(da) >= 15 and all(b.ziel == brunnen.id for b in da)
    assert all(math.dist((b.x, b.y), (brunnen.x + 0.5, brunnen.y + 0.5)) < 1 for b in da)
    sim.laufen(3)  # 14 Uhr: Zeit vorbei
    gw.schliessen()
    assert not any(b.taetigkeit == "verweilen" for b in w.bewohner.values())
    assert any(e.art == "vorhaben" and "Mal etwas anderes." in e.text for e in w.bewohner[1].gedaechtnis)


def test_ausruhen_am_lagerfeuer():
    w, sim, gw, _ = ki_welt(plan(tun="ausruhen", von=7, bis=21))
    sim.laufen(12)
    gw.schliessen()
    assert sum(b.taetigkeit == "ruhen" for b in w.bewohner.values()) >= 15


def test_umherstreifen_ist_wiederholbar():
    def lauf():
        w, sim, gw, _ = ki_welt(plan(tun="umherstreifen", von=7, bis=21))
        sim.laufen(10)
        start = {i: (b.x, b.y) for i, b in w.bewohner.items()}
        sim.laufen(4)
        gw.schliessen()
        return w, start
    w, start = lauf()
    w2, _ = lauf()
    streifer = [b for b in w.bewohner.values() if b.taetigkeit == "umherstreifen"]
    assert len(streifer) >= 15
    assert sum(math.dist(start[b.id], (b.x, b.y)) > 2 for b in streifer) >= 10  # sie kommen herum
    assert {i: (b.x, b.y) for i, b in w.bewohner.items()} == {i: (b.x, b.y) for i, b in w2.bewohner.items()}


def test_unmoegliches_wird_gemerkt_und_das_dorf_entscheidet():
    w, sim, gw, _ = ki_welt(plan(tun="ernten"))
    sim.laufen(10)
    gw.schliessen()
    b = w.bewohner[BERTA]
    assert b.plan["arbeit"] is None and "geht heute nicht" in b.plan["abgelehnt"]
    assert any(e.art == "abgelehnt" for e in b.gedaechtnis)
    assert any(x.taetigkeit in ("säen", "unterwegs") for x in w.bewohner.values())


def anlass_antwort(a):
    if a.zweck == "tagesplan":
        return {"tun": "holzen", "vorhaben": "Holz machen.", "essen": "normal"}
    if a.zweck == "anlass":
        return {"gedanke": "Ich muss helfen.", "vorhaben": "Nach Berta sehen.", "tun": "aufsuchen",
                "wen": "Berta", "bis": 16}
    return {}


def test_anlass_unfall_betroffene_und_zeugen_reagieren():
    w, sim, gw, modell = ki_welt(anlass_antwort)
    sim.laufen(10)
    berta = w.bewohner[BERTA]
    brunnen = ort(w, "Brunnen")  # Berta ist am Brunnen, die meisten holzen weiter weg
    berta.x, berta.y = brunnen.x + 0.5, brunnen.y + 0.5
    w.bewohner[ALRIK].x, w.bewohner[ALRIK].y = brunnen.x + 3.5, brunnen.y + 0.5
    nah = [b for b in w.bewohner.values() if b.id != BERTA and math.dist((b.x, b.y), (berta.x, berta.y)) <= 8]
    fern = [b for b in w.bewohner.values() if math.dist((b.x, b.y), (berta.x, berta.y)) > 8]
    w.melde("unfall", "Berta verletzt sich beim Holzen.", (BERTA,))
    sim.laufen(2)
    gw.schliessen()
    gefragt = {a.bewohner for a in modell.aufrufe if a.zweck == "anlass"}
    assert gefragt == {BERTA, *(b.id for b in nah)} and nah and fern
    assert all("Gerade eben: Berta verletzt sich" in a.nachrichten[1]["content"]
               for a in modell.aufrufe if a.zweck == "anlass")
    zeuge = w.bewohner[nah[0].id]
    assert zeuge.plan["tun"] == "aufsuchen" and zeuge.plan["treffen"] == BERTA
    assert zeuge.plan["von"] == 11 and zeuge.plan["bis"] == 16 and zeuge.plan["vorhaben"] == "Nach Berta sehen."
    assert any(e.art == "gesehen" and "Berta verletzt sich" in e.text for e in zeuge.gedaechtnis)
    assert not any(e.art == "gesehen" for e in berta.gedaechtnis)  # sie war beteiligt
    assert w.bewohner[fern[0].id].plan["tun"] == "holzen"


def test_anlaesse_je_tag_begrenzt_und_nicht_nachts():
    w, sim, gw, modell = ki_welt(lambda a: {"tun": None} if a.zweck == "anlass" else {}, pro_tag=2)
    sim.laufen(10)
    for _ in range(3):
        w.melde("eingriff", "Ein Unwetter zieht auf.")  # dorfweit: alle
        sim.laufen(1)
    sim.laufen(12)  # 23 Uhr
    w.melde("eingriff", "Nachts bebt die Erde.")
    sim.laufen(2)
    gw.schliessen()
    anlaesse = [a for a in modell.aufrufe if a.zweck == "anlass"]
    assert len(anlaesse) == 2 * 20
    assert all(b.plan.get("tun") is None for b in w.bewohner.values())  # null: Plan bleibt


def test_orte_heissen_wie_man_sie_nennt():
    from eden.simulation.handlungen import ort_finden

    w = neue_welt(DEFAULTS["welt"])
    lager = next(o for o in w.orte.values() if o.art == "lager")
    holz = next(o for o in w.orte.values() if o.art == "holzplatz")
    assert ort_finden(w, "Lagerhaus") == ort_finden(w, "lager") == lager.id
    assert ort_finden(w, "Waldrand") == ort_finden(w, " wald ") == holz.id
    assert ort_finden(w, "Süden") is None
    b = w.bewohner[1]
    assert handlungen.pruefen(w, b, {"tun": "gehen", "wo": "Lagerhaus"})["wo"] == lager.id


def test_tun_mit_dem_namen_eines_feldes():
    from eden.simulation.handlungen import ausbessern

    w = neue_welt(DEFAULTS["welt"])
    b, emma = w.bewohner[1], w.bewohner[19]
    d = ausbessern(w, {"tun": "teilnehmen"})
    assert d["tun"] is None and d["teilnehmen"] is True
    h = handlungen.pruefen(w, b, {"tun": "austausch", "austausch": {"art": "geben"}})
    assert h["tun"] is None and h["abgelehnt"] == ""
    assert "Feld „austausch“" in handlungen.pruefen(w, b, {"tun": "austausch"})["abgelehnt"]
    h = handlungen.pruefen(w, b, {"tun": "gehen", "wo": emma.name})
    assert h["tun"] == "aufsuchen" and h["treffen"] == emma.id and h["abgelehnt"] == ""
