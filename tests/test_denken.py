import json
import time
from pathlib import Path

import pytest

from eden.config import DEFAULTS
from eden.gateway.anbieter import TestModell
from eden.gateway.gateway import Gateway
from eden.simulation import denken, handeln
from eden.simulation.erschaffung import neue_welt
from eden.simulation.schleife import Simulation, systeme_mit_ki
from eden.speicher import laden

TAG = 24


def welt():
    return neue_welt(DEFAULTS["welt"])


def ki_welt(antwort, verzoegerung=0.0, warten_s=5.0, standard="test", **ki):
    """Welt + Simulation mit Test-Modell; `antwort(anfrage)` liefert den Plan (dict oder Text)."""
    modell = TestModell(verzoegerung=verzoegerung, antworten=lambda a: (
        antwort(a) if isinstance(antwort(a), str) else json.dumps(antwort(a), ensure_ascii=False)))
    # Ohne Gespräche: Diese Tests prüfen nur den Tagesplan (Gespräche: test_gespraeche.py)
    config = {**DEFAULTS, "ki": {**DEFAULTS["ki"], "standard": standard, "warten_s": warten_s,
                                 "gespraeche_pro_tag": 0, **ki}}
    gateway = Gateway(config, anbieter={"test": modell})
    d = denken.Denken(gateway, config["ki"])
    w = welt()
    return w, Simulation(w, systeme_mit_ki(d)), gateway, modell


# --- Anfrage -------------------------------------------------------------------------------


def test_anfrage_enthaelt_das_wichtige():
    w = welt()
    next(o for o in w.orte.values() if o.art == "lager").vorrat["stein"] = 50.0  # sonst ist Stein knapp
    w.melde("krankheit", "Berta ist krank geworden.", (6,))
    a = denken.tagesplan_anfrage(w, w.bewohner[6])
    system, nutzer = a.nachrichten[0]["content"], a.nachrichten[1]["content"]
    assert "Du bist Berta" in system and "Deutsch" in system and "JSON" in system
    assert "Frühling" in nutzer and "genug Nahrung für etwa 194 Tage" in nutzer and "Alrik" in nutzer
    assert "Berta ist krank geworden." in nutzer  # Erinnerung
    assert "- säen:" in nutzer and "- holzen:" in nutzer and "- ernten:" not in nutzer
    assert a.zweck == "tagesplan" and a.bewohner == 6


# --- Plan prüfen ---------------------------------------------------------------------------


def test_plan_pruefen():
    w = welt()
    b = w.bewohner[6]
    plan = denken.plan_pruefen(w, b, {"tun": "Holz", "essen": "eher sparsam", "wen": "alrik",
                                      "von": "8", "bis": "12:00", "vorhaben": "Holz für alle.",
                                      "gedanke": "Brrr.", "ziel": "Überleben"}, 3)
    assert plan == {"tag": 3, "tun": "holzen", "arbeit": "holzen", "wo": None, "treffen": 17, "bau": None,
                    "von": 8, "bis": 12, "vorhaben": "Holz für alle.", "abgelehnt": "",
                    "austausch": None, "partnerschaft": None, "lehren": None, "schenken": None, "werkstueck": None, "ertrag": "lager",
                    "essen": "sparsam", "gedanke": "Brrr.", "ziel": "Überleben"}
    b.plan = plan
    plan2 = denken.plan_pruefen(w, b, {"tun": "Burg bauen", "wen": "Niemand"}, 4)
    assert plan2["arbeit"] is None and plan2["treffen"] is None and plan2["essen"] == "normal"
    assert "burg bauen" in plan2["abgelehnt"]
    assert plan2["ziel"] == "Überleben"  # Ziel bleibt, wenn keins genannt wird
    assert denken.plan_pruefen(w, b, None, 4) is None
    alt = denken.plan_pruefen(w, b, {"arbeit": "keine", "treffen": "Alrik"}, 4)  # Antworten vor 6.1
    assert alt["tun"] == "nichts" and alt["arbeit"] == "keine" and alt["treffen"] == 17


# --- Im Ablauf -----------------------------------------------------------------------------


def test_plan_bestimmt_die_arbeit():
    w, sim, gw, modell = ki_welt(lambda a: {"gedanke": "Steine!", "arbeit": "steine", "essen": "normal"})
    sim.laufen(10)  # bis 10:00 am ersten Tag
    gw.schliessen()
    assert len(modell.aufrufe) == 20 and all(a.zweck == "tagesplan" for a in modell.aufrufe)
    arbeitend = [b for b in w.bewohner.values() if b.taetigkeit in ("steine", "unterwegs")]
    assert len(arbeitend) >= 15  # alle wollten Steine – nicht säen, wie es das Dorf bräuchte
    assert not any(b.taetigkeit == "säen" for b in w.bewohner.values())
    assert all(b.plan["arbeit"] == "steine" for b in w.bewohner.values())
    assert any(e.art == "gedanke" and "Steine!" in e.text for e in w.bewohner[1].gedaechtnis)


def test_unmoegliche_arbeit_faellt_auf_regeln_zurueck():
    w, sim, gw, _ = ki_welt(lambda a: {"arbeit": "ernten"})  # im Frühling nicht möglich
    sim.laufen(10)
    gw.schliessen()
    assert any(b.taetigkeit == "säen" for b in w.bewohner.values())


def test_keine_arbeit_heisst_frei():
    w, sim, gw, _ = ki_welt(lambda a: {"arbeit": "keine"})
    sim.laufen(11)
    gw.schliessen()
    assert not any(b.taetigkeit in ("säen", "holzen", "steine") for b in w.bewohner.values())


def test_unbrauchbare_antwort_heisst_regeln():
    w, sim, gw, _ = ki_welt(lambda a: "Ich weiß nicht so recht.")
    sim.laufen(10)
    gw.schliessen()
    assert all(b.plan == {} for b in w.bewohner.values())
    assert any(b.taetigkeit == "säen" for b in w.bewohner.values())


def test_sparsam_essen():
    b = welt().bewohner[6]
    b.beduerfnisse["saettigung"] = 30.0  # hungrig, aber noch nicht „echt hungrig“
    assert handeln.entscheide(b, nacht=False, essen_da=True)[0] == "essen"
    assert handeln.entscheide(b, nacht=False, essen_da=True, sparsam=True) is None
    b.beduerfnisse["saettigung"] = 20.0
    assert handeln.entscheide(b, nacht=False, essen_da=True, sparsam=True)[0] == "essen"


def test_sparsame_verbrauchen_weniger():
    def verbrauch(essen):
        w, sim, gw, _ = ki_welt(lambda a: {"arbeit": "holzen", "essen": essen})
        lager = next(o for o in w.orte.values() if o.art == "lager")
        vorher = lager.vorrat["nahrung"]
        sim.laufen(10 * TAG)
        gw.schliessen()
        return vorher - lager.vorrat["nahrung"]

    assert verbrauch("sparsam") < verbrauch("normal") * 0.85


def test_regeln_heisst_keine_anfragen():
    w, sim, gw, modell = ki_welt(lambda a: {"arbeit": "steine"}, standard="regeln")
    sim.laufen(TAG)
    gw.schliessen()
    assert modell.aufrufe == [] and all(b.plan == {} for b in w.bewohner.values())


def test_einzelner_bewohner_mit_ki():
    w, sim, gw, modell = ki_welt(lambda a: {"arbeit": "steine"}, standard="regeln")
    w.bewohner[6].modell = "test"
    sim.laufen(10)
    gw.schliessen()
    assert [a.bewohner for a in modell.aufrufe] == [6]
    assert w.bewohner[6].plan["arbeit"] == "steine" and w.bewohner[1].plan == {}


def test_welt_wartet_kurz_und_nimmt_spaete_plaene_noch_an():
    w, sim, gw, _ = ki_welt(lambda a: {"arbeit": "steine"}, verzoegerung=0.4, warten_s=0.05)
    beginn = time.monotonic()
    sim.laufen(8)  # bis 08:00 – die Welt hat um 07:00 nur 0,05 s gewartet
    assert time.monotonic() - beginn < 0.4
    assert all(b.plan == {} for b in w.bewohner.values())
    time.sleep(1.6)  # 20 Anfragen à 0,4 s, je 8 gleichzeitig
    sim.laufen(1)  # jetzt sind die Pläne da und gelten ab sofort
    gw.schliessen()
    assert all(b.plan.get("arbeit") == "steine" for b in w.bewohner.values())


def test_plan_gilt_nur_fuer_heute():
    w = welt()
    b = w.bewohner[6]
    b.plan = {"tag": 0, "arbeit": "steine"}
    assert denken.aktueller_plan(w, b)["arbeit"] == "steine"
    w.tick = TAG
    assert denken.aktueller_plan(w, b) == {}


def test_plan_wird_gespeichert(tmp_path: Path):
    _, sim, gw, _ = ki_welt(lambda a: {"arbeit": "holzen", "ziel": "Ein warmes Haus"})
    sim.laufen(10, tmp_path / "w.db")
    gw.schliessen()
    assert laden(tmp_path / "w.db").bewohner[6].plan["ziel"] == "Ein warmes Haus"


@pytest.mark.parametrize("antwort", ['```json\n{"arbeit": "steine"}\n```', '{"arbeit": "steine"}'])
def test_json_auch_im_codeblock(antwort):
    w, sim, gw, _ = ki_welt(lambda a: antwort)
    sim.laufen(10)
    gw.schliessen()
    assert w.bewohner[1].plan["arbeit"] == "steine"


def test_fehlende_arbeit_heisst_regeln_nicht_freizeit():
    """Beobachtung vom Windows-PC: Mit dem Test-Modell hatten tagsüber alle frei."""
    w = welt()
    b = w.bewohner[6]
    for daten in ({}, {"arbeit": None}, {"arbeit": ""}):
        assert denken.plan_pruefen(w, b, daten, 0)["arbeit"] is None
    assert denken.plan_pruefen(w, b, {"arbeit": "nichts"}, 0)["arbeit"] == "keine"


def test_test_modell_ohne_vorgaben_laesst_das_dorf_arbeiten():
    from collections import Counter

    config = {**DEFAULTS, "ki": {**DEFAULTS["ki"], "standard": "test"}}
    gateway = Gateway(config)
    w = welt()
    sim = Simulation(w, systeme_mit_ki(denken.Denken(gateway, config["ki"])))
    sim.laufen(TAG + 12)
    gateway.schliessen()
    assert Counter(b.taetigkeit for b in w.bewohner.values())["frei"] < 5
    assert all(b.plan.get("gedanke") == "Ein ruhiger Tag." for b in w.bewohner.values())


# --- Kontrolllauf ohne Phase 6 -------------------------------------------------------------


def test_ohne_gesellschaft_nur_was_phase4_bot():
    w = welt()
    nutzer = denken.tagesplan_anfrage(w, w.bewohner[6], gesellschaft=False).nachrichten[1]["content"]
    assert "- holzen:" in nutzer and "- aufsuchen:" in nutzer and "- nichts:" in nutzer
    for weg in ("Habe", "austausch", "einberufen", "Dorfregeln", "umherstreifen", '"wo"', '"von"', "ertrag"):
        assert weg not in nutzer, weg
    b = w.bewohner[6]
    plan = denken.plan_pruefen(w, b, {"tun": "umherstreifen", "ertrag": "behalten", "von": 9,
                                      "austausch": {"art": "nehmen", "ware": "nahrung", "menge": 3}}, 0,
                               gesellschaft=False)
    assert plan["tun"] is None and plan["abgelehnt"] and plan["austausch"] is None
    assert plan["ertrag"] == "lager" and plan["von"] is None


def test_ohne_gesellschaft_keine_anlaesse_und_versammlungen():
    zwecke = []

    def antwort(a):
        zwecke.append(a.zweck)
        return {"tun": "holzen", "einberufen": {"anliegen": "Lager", "ort": "Lagerfeuer", "stunde": 12}}

    w, sim, gateway, _ = ki_welt(antwort, gesellschaft=False)
    sim.laufen(9)
    w.melde("unfall", "Alrik hat sich verletzt.", (1,))
    sim.laufen(TAG + 12)
    gateway.schliessen()
    assert not w.versammlungen and set(zwecke) <= {"tagesplan", "rueckblick"}


def test_ertrag_ist_eine_gewohnheit():
    from eden.config import DEFAULTS as D
    from eden.simulation.erschaffung import neue_welt as nw

    w = nw(D["welt"])
    b = w.bewohner[1]
    assert denken.plan_pruefen(w, b, {"tun": "holzen"}, 0)["ertrag"] == "lager"
    b.plan = denken.plan_pruefen(w, b, {"tun": "holzen", "ertrag": "behalten"}, 0)
    assert denken.plan_pruefen(w, b, {"tun": "holzen"}, 1)["ertrag"] == "behalten"
    assert "bisher: du behältst es" in denken.tagesplan_anfrage(w, b).nachrichten[1]["content"]
    assert denken.plan_pruefen(w, b, {"ertrag": "lager"}, 2)["ertrag"] == "lager"
