"""Gemeinsames Tun bleibt in Erinnerung: zusammen arbeiten, bauen, essen, lehren."""

import random

from eden.config import DEFAULTS
from eden.simulation import miteinander, rueckblick
from eden.simulation.erschaffung import neue_welt

TAG = 24


def welt_mit_gruppe():
    w = neue_welt(DEFAULTS["welt"])
    for i, b in enumerate(w.bewohner.values()):
        b.x, b.y, b.taetigkeit = 60.0 - i, 60.0, "frei"
    a, b, c = w.bewohner[1], w.bewohner[2], w.bewohner[3]
    for x, dx in ((a, 0.0), (b, 1.0), (c, 2.0)):
        x.x, x.y, x.taetigkeit = 10.0 + dx, 10.0, "holzen"
    return w, a, b, c


def gemeinsam(b):
    return [e.text for e in b.gedaechtnis if e.art == miteinander.ART]


def test_wer_zusammen_arbeitet_merkt_es_sich_einmal_am_tag():
    w, a, b, c = welt_mit_gruppe()
    for _ in range(3):
        miteinander.system_miteinander(w, random.Random(0))
        w.tick += 1
    assert gemeinsam(a) == [f"Ich habe mit {b.name} und {c.name} Holz gehackt."]
    assert a.gedaechtnis[-1].beteiligte == (b.id, c.id)
    # wer später dazukommt, wird nachgetragen; ein neuer Tag beginnt von vorn
    d = w.bewohner[4]
    d.x, d.y, d.taetigkeit = 9.0, 10.0, "holzen"
    miteinander.system_miteinander(w, random.Random(0))
    assert gemeinsam(a)[-1] == f"Ich habe mit {d.name} Holz gehackt."
    w.tick = TAG + 8
    miteinander.system_miteinander(w, random.Random(0))
    assert len(gemeinsam(a)) == 3


def test_andere_taetigkeit_oder_ferne_zaehlt_nicht():
    w, a, b, c = welt_mit_gruppe()
    b.taetigkeit = "steine"
    c.x = 10.0 + miteinander.NAH + 1
    miteinander.system_miteinander(w, random.Random(0))
    assert gemeinsam(a) == []


def test_zusammen_bauen_und_essen():
    w, a, b, c = welt_mit_gruppe()
    ort = next(o for o in w.orte.values() if o.art == "lager")
    a.taetigkeit = b.taetigkeit = "bauen"
    a.ziel = b.ziel = ort.id
    c.taetigkeit = "essen"
    w.bewohner[4].x, w.bewohner[4].y, w.bewohner[4].taetigkeit = 12.0, 10.0, "essen"
    miteinander.system_miteinander(w, random.Random(0))
    assert gemeinsam(a) == [f"Ich habe mit {b.name} an {ort.name} gebaut."]
    assert gemeinsam(c) == [f"Ich habe mit {w.bewohner[4].name} gegessen."]


def test_lehren_bleibt_beiden_in_erinnerung():
    w, a, b, c = welt_mit_gruppe()
    c.taetigkeit = "frei"
    a.fertigkeiten, b.fertigkeiten = {"holz": 0.9}, {"holz": 0.1}
    a.plan = {"lehren": b.id}
    for _ in range(2):
        miteinander.system_miteinander(w, random.Random(0))
    assert f"{a.name} hat mir beim Holzhacken etwas beigebracht." in gemeinsam(b)
    assert gemeinsam(a).count(f"Ich habe {b.name} beim Holzhacken etwas beigebracht.") == 1


def test_gemeinsames_bringt_die_person_in_den_rueckblick():
    w, a, b, _c = welt_mit_gruppe()
    w.tick = 10
    miteinander.system_miteinander(w, random.Random(0))
    assert b.id in rueckblick.personen_heute(w, a)
    w.tick = 21
    assert f"Mit wem du heute zu tun hattest: {b.name}" in rueckblick.rueckblick_anfrage(w, a).nachrichten[1]["content"]
