"""Was man anderen ansieht: Not in Sichtweite, Nahrung nur grob und aus der Nähe."""

import random

from eden.config import DEFAULTS
from eden.simulation import anblick, austausch, denken, gespraeche
from eden.simulation.erschaffung import neue_welt

TAG = 24


def welt_zu_zweit(abstand: float):
    """Zwei wache Bewohner im gegebenen Abstand, alle anderen weit weg."""
    w = neue_welt(DEFAULTS["welt"])
    for b in w.bewohner.values():
        b.x, b.y, b.taetigkeit = 60.0, 60.0, "frei"
    a, b = w.bewohner[1], w.bewohner[2]
    a.x, a.y, b.x, b.y = 10.0, 10.0, 10.0 + abstand, 10.0
    return w, a, b


def anblicke(b):
    return [e.text for e in b.gedaechtnis if e.art == anblick.ART]


def test_not_ist_in_sichtweite_zu_sehen():
    w, a, b = welt_zu_zweit(5.0)
    b.beduerfnisse["saettigung"] = 0.0
    b.krankheit = 30.0
    assert anblick.anblick_text(w, a, b) == "sieht ausgehungert aus, ist krank"
    b.x = 10.0 + anblick.SICHTWEITE + 1
    assert anblick.anblick_text(w, a, b) == ""


def test_nahrung_nur_grob_und_nur_aus_der_naehe():
    w, a, b = welt_zu_zweit(2.0)
    b.habe["nahrung"] = 5.0
    assert anblick.anblick_text(w, a, b) == "hat etwas Nahrung bei sich"
    b.habe["nahrung"] = 570.0
    assert anblick.anblick_text(w, a, b) == "hat viel Nahrung bei sich"  # nie die genaue Menge
    b.habe.update(holz=200.0, stein=3.0)
    assert anblick.anblick_text(w, a, b) == "hat viel Nahrung, viel Holz und etwas Stein bei sich"
    b.x = 10.0 + anblick.NAH + 1
    assert anblick.anblick_text(w, a, b) == ""


def test_wache_merken_sich_auffaelliges_nur_einmal():
    w, a, b = welt_zu_zweit(2.0)
    b.beduerfnisse["saettigung"] = 10.0
    b.habe["nahrung"] = 3.0  # „etwas Nahrung“ fällt nicht auf
    for _ in range(5):
        anblick.system_anblick(w, random.Random(0))
        w.tick += 1
    assert anblicke(a) == [f"Ich sah: {b.name} sieht hungrig aus."]
    assert a.gedaechtnis[-1].beteiligte == (b.id,)
    # nach ein paar Tagen wieder, falls es noch so ist
    w.tick += anblick.MERKEN_NACH_TAGEN * TAG
    anblick.system_anblick(w, random.Random(0))
    assert len(anblicke(a)) == 2


def test_wer_schlaeft_sieht_nichts_und_gesunde_fallen_nicht_auf():
    w, a, b = welt_zu_zweit(2.0)
    anblick.system_anblick(w, random.Random(0))
    assert anblicke(a) == []
    b.beduerfnisse["saettigung"] = 0.0
    a.taetigkeit = "schlafen"
    anblick.system_anblick(w, random.Random(0))
    assert anblicke(a) == []
    assert anblicke(w.bewohner[3]) == []  # weit weg


def test_viel_faellt_auf_etwas_nicht():
    w, a, b = welt_zu_zweit(2.0)
    b.habe.update(nahrung=100.0, holz=5.0, stein=80.0)
    anblick.system_anblick(w, random.Random(0))
    assert anblicke(a) == [f"Ich sah: {b.name} hat viel Nahrung und viel Stein bei sich."]


def test_prompts_zeigen_den_anblick():
    w, a, b = welt_zu_zweit(2.0)
    b.beduerfnisse["saettigung"] = 0.0
    b.habe["nahrung"] = 40.0
    plan = denken.tagesplan_anfrage(w, a).nachrichten[1]["content"]
    assert f"Gerade in deiner Nähe: {b.name} (tut gerade nichts Bestimmtes, sieht ausgehungert aus, " \
        "hat viel Nahrung bei sich)." in plan
    rede = gespraeche.rede_anfrage(w, a, b).nachrichten[1]["content"]
    assert f"Was du an {b.name} siehst: sieht ausgehungert aus, hat viel Nahrung bei sich." in rede
    angebot = {"ware": "stein", "menge": 50.0, "will_ware": "nahrung", "will_menge": 1.0}
    tausch = austausch.tausch_anfrage(w, b, a, angebot).nachrichten[1]["content"]
    assert f"Was du an {b.name} siehst: sieht ausgehungert aus, hat viel Nahrung bei sich." in tausch


def test_niemand_in_der_naehe_keine_zeile():
    w, a, _b = welt_zu_zweit(30.0)
    assert "Gerade in deiner Nähe" not in denken.tagesplan_anfrage(w, a).nachrichten[1]["content"]
