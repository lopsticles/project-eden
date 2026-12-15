"""Wahrnehmungen nach der Testwoche: Lagerbuch, Lagerveränderung, erklärte Eingriffe, Tagesbilanz
(wen man wobei sah, eigene Leistung, verfehlte Treffen), Mithören und Frieren."""

import random

from eden.config import DEFAULTS
from eden.simulation import anblick, denken, eingriffe, gedaechtnis, lagerbuch, tagesgeschehen
from eden.simulation.erschaffung import neue_welt
from eden.simulation.schleife import Simulation

TAG = 24


def welt():
    w = neue_welt(DEFAULTS["welt"])
    for i, b in enumerate(w.bewohner.values()):
        b.x, b.y, b.taetigkeit = 60.0 - i, 60.0, "frei"
    return w


def lager(w):
    return next(o for o in w.orte.values() if o.art == "lager")


def erinnert(b, art):
    return [e.text for e in b.gedaechtnis if e.art == art]


def test_lagerbuch_fasst_zusammen_und_heimliches_fehlt():
    w = welt()
    otto, emma = w.bewohner[11], w.bewohner[19]
    for _ in range(3):
        lagerbuch.eintragen(w, otto, "holz", 3.0, "gehackt")
    lagerbuch.eintragen(w, emma, "nahrung", -1, "gegessen")
    eingriffe.vorrat(w, nahrung=-500)
    text = lagerbuch.seit_text(w, 0)
    assert text == "Nahrung: −500 (verdorben), Emma −1 (gegessen); Holz: Otto +9 (gehackt)"
    assert len(w.aufzeichnungen["lagerbuch"]) == 3


def test_eingriff_nennt_eine_ursache():
    w = welt()
    text = eingriffe.vorrat(w, nahrung=-600, holz=-15000, stein=200)
    assert "Mäuse und Fäulnis verderben 600 Nahrung im Lager." in text
    assert "Nässe lässt" in text and "Im Lager findet sich mehr als gedacht: 200 Stein." in text
    assert "verändert" not in text


def test_lagerveraenderung_seit_gestern_frueh():
    w = welt()
    lager(w).vorrat["nahrung"] = 100.0  # knapp: nur dann steht das Lager ausführlich im Plan
    w.tick = 5
    lagerbuch.system_lagerbuch(w, random.Random(0))
    lager(w).vorrat["nahrung"] -= 40
    lager(w).vorrat["holz"] += 60
    w.tick = TAG + 5
    assert lagerbuch.veraenderung_text(w) == "seit gestern früh: Nahrung −40, Holz +60"
    plan = denken.tagesplan_anfrage(w, w.bewohner[1]).nachrichten[1]["content"]
    assert "(seit gestern früh: Nahrung −40, Holz +60)." in plan


def test_wer_am_lager_ist_liest_einmal_am_tag_im_buch():
    w = welt()
    otto, emma = w.bewohner[11], w.bewohner[19]
    lagerbuch.eintragen(w, otto, "holz", 30.0, "gehackt")
    emma.x, emma.y = lager(w).x, lager(w).y
    w.tick = 10
    for _ in range(3):
        lagerbuch.system_lagerbuch(w, random.Random(0))
        w.tick += 1
    assert erinnert(emma, lagerbuch.ART) == ["Im Lagerbuch steht seit gestern: Holz: Otto +30 (gehackt)."]
    assert erinnert(otto, lagerbuch.ART) == []  # weit weg


def test_lagerbuch_im_lauf():
    w = neue_welt(DEFAULTS["welt"])
    Simulation(w).laufen(3 * TAG)
    zwecke = {e["zweck"] for e in w.aufzeichnungen["lagerbuch"]}
    assert "gegessen" in zwecke
    assert w.aufzeichnungen["lager_gestern"]["tick"] == 2 * TAG + 5


def heute_mit_plan(w, b, **plan):
    b.plan = {"tag": w.tick // TAG, **plan}


def test_bilanz_wen_ich_wobei_sah_was_ich_schaffte_und_das_verfehlte_treffen():
    w = welt()
    w.tick = 8
    a, otto, emma = w.bewohner[1], w.bewohner[11], w.bewohner[19]
    heute_mit_plan(w, a, treffen=emma.id)
    a.x, a.y, otto.x, otto.y, otto.taetigkeit = 10.0, 10.0, 12.0, 10.0, "holzen"
    for _ in range(3):
        tagesgeschehen.system_tagesgeschehen(w, random.Random(0))
        w.tick += 1
    otto.taetigkeit = "frei"
    tagesgeschehen.system_tagesgeschehen(w, random.Random(0))
    tagesgeschehen.leisten(w, a, "Holz gehackt", 14.2, "ins Lager")
    tagesgeschehen.leisten(w, a, "Stunden an Heinrichs_Scheune gebaut", 3.0, "")
    tagesgeschehen.bilanz(w, a)
    tagesgeschehen.bilanz(w, a)  # nur einmal am Tag
    texte = erinnert(a, tagesgeschehen.ART)
    assert texte == [
        (f"Wen ich heute wie lange sah (ich war 4 Std. wach; was jemand tat, während ich ihn nicht sah, "
        f"weiß ich nicht): {otto.name} 4 Std. (3 beim Holzhacken, 1 ohne Arbeit)."),
        "Heute habe ich geschafft: 14 Holz gehackt (ins Lager), 3 Stunden an Heinrichs_Scheune gebaut.",
        f"Ich wollte mit {emma.name} reden, bin aber nicht dazu gekommen, sie aufzusuchen.",
    ]


def test_treffen_gefunden_aber_beschaeftigt():
    w = welt()
    w.tick = 9
    a, emma = w.bewohner[1], w.bewohner[19]
    heute_mit_plan(w, a, treffen=emma.id)
    a.x, a.y, a.taetigkeit = 10.0, 10.0, "besuchen"
    emma.x, emma.y, emma.taetigkeit = 11.0, 10.0, "säen"
    tagesgeschehen.system_tagesgeschehen(w, random.Random(0))
    assert tagesgeschehen.treffen_text(w, a, a.plan) == (
        f"Ich wollte mit {emma.name} reden. Ich habe sie gefunden, sie war beim Säen – "
        "zu einem Gespräch kam es nicht.")
    a.plan["getroffen"] = True
    assert tagesgeschehen.treffen_text(w, a, a.plan) == ""


def test_ohne_plan_wird_nichts_beobachtet():
    w = welt()
    a = w.bewohner[1]
    tagesgeschehen.system_tagesgeschehen(w, random.Random(0))
    tagesgeschehen.leisten(w, a, "Holz gehackt", 3.0, "ins Lager")
    tagesgeschehen.bilanz(w, a)
    assert a.plan == {} and erinnert(a, tagesgeschehen.ART) == []


def test_naehe_zeigt_was_jemand_tut():
    w = welt()
    a, otto = w.bewohner[1], w.bewohner[11]
    a.x, a.y, otto.x, otto.y, otto.taetigkeit = 10.0, 10.0, 12.0, 10.0, "holzen"
    assert anblick.nahe_text(w, a) == f"{otto.name} (hackt Holz)"


def test_wer_im_winter_ohne_holz_am_feuer_schlaeft_friert():
    w = welt()
    a, otto = w.bewohner[1], w.bewohner[11]
    a.x, a.y, otto.x, otto.y, otto.taetigkeit, otto.ziel = 10.0, 10.0, 11.0, 10.0, "schlafen", None
    w.tick = 280 * TAG  # Winter
    lager(w).vorrat["holz"] = 0.0
    assert "friert" in anblick.anblick_text(w, a, otto)
    lager(w).vorrat["holz"] = 50.0
    assert "friert" not in anblick.anblick_text(w, a, otto)


def test_mithoeren():
    from eden.simulation.gespraeche import Gespraech, Gespraeche

    w = welt()
    a, b, c, d = (w.bewohner[i] for i in (1, 2, 3, 4))
    a.x, a.y, b.x, b.y, c.x, c.y = 10.0, 10.0, 11.0, 10.0, 12.0, 10.0
    g = Gespraech(a=a.id, b=b.id, beginn=0, gesagt="Hallo.", erwidert="Guten Tag.",
                  eindruck_b={"eindruck": "neutral", "vertrauen": "gleich", "merken": ""})
    Gespraeche(None)._abschliessen(w, a, b, g, {"eindruck": "neutral", "vertrauen": "gleich", "merken": ""})
    gehoert = f"Ich hörte, wie {a.name} zu {b.name} sagte: „Hallo.“ {b.name} antwortete: „Guten Tag.“"
    assert erinnert(c, "gehoert") == [gehoert]
    assert erinnert(d, "gehoert") == [] and erinnert(a, "gehoert") == []
    assert gedaechtnis.SICHTWEITE >= 3


def test_gespraech_kennt_ort_lage_und_eigenen_zustand():
    from eden.simulation import gespraeche

    w = welt()
    a, b = w.bewohner[1], w.bewohner[2]
    brunnen = next(o for o in w.orte.values() if o.art == "brunnen")
    a.x, a.y, b.x, b.y = brunnen.x, brunnen.y, brunnen.x + 1, brunnen.y
    a.beduerfnisse["saettigung"] = 40.0
    a.plan = {"tag": 0, "vorhaben": "Ich gehe heute Holz hacken."}
    w.tick = 280 * TAG + 10  # Winter
    lager(w).vorrat["holz"] = 0.0
    text = gespraeche.rede_anfrage(w, a, b).nachrichten[1]["content"]
    assert f"Ihr seid hier: {brunnen.name}. Es ist Winter, das Brennholz im Lager ist aufgebraucht." in text
    assert "Dein Zustand (0 schlecht – 100 gut): Sättigung 40" in text
    a.plan["tag"] = w.tick // TAG
    assert "Was du heute vorhast: Ich gehe heute Holz hacken." in gespraeche.rede_anfrage(w, a, b).nachrichten[1]["content"]


def test_dorf_weiss_wer_mit_wem_und_wer_wo_schlaeft():
    from eden.simulation import bauen, familie

    w = welt()
    a, otto, emma = w.bewohner[1], w.bewohner[11], w.bewohner[19]
    otto.familie["partner"] = [emma.id]
    emma.familie["partner"] = [otto.id]
    assert familie.dorf_text(w, a) == f"Paare im Dorf: {otto.name} und {emma.name}."
    assert familie.dorf_text(w, otto) == f"Paare im Dorf: du und {emma.name}."
    assert bauen.wohnen_text(w, a) == ""
    plan = denken.tagesplan_anfrage(w, a).nachrichten[1]["content"]
    assert f"Paare im Dorf: {otto.name} und {emma.name}." in plan


def test_heimliches_nur_aus_der_naehe_und_werkstatt_ohne_material_ist_keine_faulheit():
    w = welt()
    a, otto = w.bewohner[1], w.bewohner[11]
    a.x, a.y, otto.x, otto.y, otto.taetigkeit = 10.0, 10.0, 16.0, 10.0, "einbrechen"
    assert tagesgeschehen.jetzt_text(a, otto) == "hält sich hier auf"
    otto.x = 12.0
    assert tagesgeschehen.jetzt_text(a, otto) == "macht sich heimlich an einer Scheune zu schaffen"
    otto.taetigkeit = "ohne_material"
    assert tagesgeschehen.jetzt_text(a, otto) == "steht an der Werkstatt, es fehlt Material"


def test_essen_steht_als_eine_zeile():
    w = welt()
    for i in (11, 19, 1):
        lagerbuch.eintragen(w, w.bewohner[i], "nahrung", -1, "gegessen")
    lagerbuch.eintragen(w, w.bewohner[11], "nahrung", -4, "genommen")
    assert lagerbuch.seit_text(w, 0) == f"Nahrung: {w.bewohner[11].name} −4 (genommen), 3 Personen zusammen −3 (gegessen)"


def test_tagesplan_zeigt_was_man_selbst_im_lagerbuch_las():
    """Testwelt 54644: Alle lasen das Buch, aber die Erinnerung kam kaum je in eine Anfrage."""
    w = welt()
    lager(w).vorrat["nahrung"] = 100.0  # knapp: nur dann steht das Lager ausführlich im Plan
    otto, emma = w.bewohner[11], w.bewohner[19]
    lagerbuch.eintragen(w, otto, "stein", -5.0, "genommen")
    emma.x, emma.y = lager(w).x, lager(w).y
    w.tick = 15
    lagerbuch.system_lagerbuch(w, random.Random(0))
    w.tick = TAG + 5
    plan = denken.tagesplan_anfrage(w, emma).nachrichten[1]["content"]
    zeilen = plan.split("\n")
    i = next(n for n, z in enumerate(zeilen) if z.startswith("Im Lager:"))
    assert zeilen[i + 1] == ("Im Lagerbuch am Lager hast du gestern nachmittags gelesen, was seit dem Tag davor "
                             "darin steht: Stein: Otto −5 (genommen). " + lagerbuch.AUTOMATISCH)
    plan = denken.tagesplan_anfrage(w, otto).nachrichten[1]["content"]
    assert "Ins Lagerbuch (man liest es am Lager) hast du seit gestern nicht geschaut." in plan
    w.tick = 2 * TAG + 5  # was älter als ein Tag ist, gilt nicht mehr als frisch gelesen
    plan = denken.tagesplan_anfrage(w, emma).nachrichten[1]["content"]
    assert "hast du seit gestern nicht geschaut" in plan
