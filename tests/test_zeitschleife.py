from pathlib import Path

from eden.config import DEFAULTS
from eden.simulation import kalender
from eden.simulation.erschaffung import neue_welt
from eden.simulation.schleife import Simulation
from eden.speicher import ereignisse_lesen, laden

TPT = 24


def welt(startwert: int = 4711):
    return neue_welt({**DEFAULTS["welt"], "startwert": startwert, "ticks_pro_tag": TPT})


def test_kalender_beginn():
    z = kalender.zeitpunkt(0, TPT)
    assert (z.jahr, z.tag_im_jahr, z.jahreszeit, z.stunde) == (1, 1, "Frühling", 0)


def test_kalender_uebergaenge():
    assert kalender.zeitpunkt(90 * TPT, TPT).jahreszeit == "Sommer"
    assert kalender.zeitpunkt(360 * TPT - 1, TPT).jahreszeit == "Winter"
    z = kalender.zeitpunkt(360 * TPT + 13, TPT)
    assert (z.jahr, z.tag_im_jahr, z.stunde) == (2, 1, 13)
    assert str(kalender.zeitpunkt(141 * TPT + 6, TPT)) == "Tag 142 · Sommer · Jahr 1 · 06:00"


def test_kalender_andere_tickrate():
    z = kalender.zeitpunkt(5, 12)  # 12 Ticks pro Tag = 2 Stunden pro Tick
    assert (z.stunde, z.minute) == (10, 0)


def test_uhr_laeuft():
    sim = Simulation(welt())
    sim.laufen(50)
    assert sim.welt.tick == 50


def test_gleicher_startwert_gleicher_verlauf():
    a, b = Simulation(welt()), Simulation(welt())
    a.laufen(3 * TPT)
    b.laufen(3 * TPT)
    assert a.welt == b.welt


def test_anderer_startwert_anderer_verlauf():
    a, b = Simulation(welt(1)), Simulation(welt(2))
    # Bei einer Versammlung können mittags alle am selben Ort stehen.
    def wege(sim):
        verlauf = []
        for _ in range(TPT + 12):
            sim.laufen(1)
            verlauf.append([(person.x, person.y) for person in sim.welt.bewohner.values()])
        return verlauf

    assert wege(a) != wege(b)


def test_nachts_ruhe_tagsueber_bewegung():
    sim = Simulation(welt())
    sim.laufen(3)  # bis 03:00 sind alle am Lagerfeuer angekommen und schlafen
    vorher = {b.id: (b.x, b.y) for b in sim.welt.bewohner.values()}
    sim.laufen(4)  # 03:00 bis 06:00 – Ruhe
    assert vorher == {b.id: (b.x, b.y) for b in sim.welt.bewohner.values()}
    sim.laufen(3)  # ab 07:00 wach
    assert vorher != {b.id: (b.x, b.y) for b in sim.welt.bewohner.values()}


def test_abbrechen_und_fortsetzen_ergibt_gleichen_verlauf(tmp_path: Path):
    durchgehend = Simulation(welt())
    durchgehend.laufen(4 * TPT + 5, tmp_path / "a.db")

    pfad = tmp_path / "b.db"
    Simulation(welt()).laufen(2 * TPT + 3, pfad)
    fortgesetzt = Simulation(laden(pfad))
    fortgesetzt.laufen(2 * TPT + 2, pfad)

    assert laden(pfad) == laden(tmp_path / "a.db")
    ohne_id = [(e.tick, e.art, e.text) for e in ereignisse_lesen(pfad)]
    assert ohne_id == [(e.tick, e.art, e.text) for e in ereignisse_lesen(tmp_path / "a.db")]


def test_jahreszeiten_und_geburtstage_im_protokoll(tmp_path: Path):
    pfad = tmp_path / "welt.db"
    Simulation(welt()).laufen(kalender.ticks_pro_jahr(TPT) + 1, pfad)
    protokoll = list(ereignisse_lesen(pfad))
    arten = [e.art for e in protokoll]
    assert arten.count("jahreszeit") == 5  # vier im ersten Jahr + Frühling im zweiten
    assert arten.count("neues_jahr") == 1
    # jeder einmal je Lebensjahr – Standard: 4 Lebensjahre je Simulationsjahr (Phase 8.1)
    assert arten.count("geburtstag") == 20 * DEFAULTS["welt"]["lebensjahre_pro_jahr"] == 80


# --- Lebenszeit (Phase 8.1) ------------------------------------------------------------------


def test_lebensjahre_pruefen_und_alter():
    import pytest

    assert kalender.lebensjahre_pruefen(4, TPT) == 4 and kalender.lebensjahre_pruefen("1", TPT) == 1
    for falsch in (0, -2, 7, "viel", None):
        with pytest.raises(ValueError):
            kalender.lebensjahre_pruefen(falsch, TPT)
    jahr = kalender.ticks_pro_jahr(TPT)
    assert kalender.alter_in_jahren(-jahr, jahr, TPT) == 2
    assert kalender.alter_in_jahren(-jahr, jahr, TPT, lebensjahre=4) == 8


def test_startalter_gleich_aber_schneller_altern():
    langsam = neue_welt({**DEFAULTS["welt"], "lebensjahre_pro_jahr": 1})
    schnell = neue_welt({**DEFAULTS["welt"], "lebensjahre_pro_jahr": 4})
    assert schnell.lebensjahre == 4 and langsam.lebensjahre == 1
    jetzt = [kalender.alter(w, b.geburtstick) for w in (langsam, schnell) for b in w.bewohner.values()]
    assert jetzt[:20] == jetzt[20:]  # gleiche Startalter
    schnell.tick = langsam.tick = kalender.ticks_pro_jahr(TPT)
    for a, b in zip(langsam.bewohner.values(), schnell.bewohner.values(), strict=True):
        assert kalender.alter(schnell, b.geburtstick) - kalender.alter(langsam, a.geburtstick) == 3


def test_lebensjahre_werden_gespeichert(tmp_path: Path):
    from eden.speicher import speichern

    w = neue_welt({**DEFAULTS["welt"], "lebensjahre_pro_jahr": 3})
    speichern(w, tmp_path / "w.db")
    assert laden(tmp_path / "w.db").lebensjahre == 3


def test_altersschwaeche_je_lebensjahr():
    import random

    from eden.simulation import gesundheit

    toten = {}
    for faktor in (1, 4):
        tote = 0
        for versuch in range(400):
            w = neue_welt({**DEFAULTS["welt"], "bewohner": 2, "lebensjahre_pro_jahr": faktor})
            for b in w.bewohner.values():
                b.geburtstick = -70 * kalender.ticks_pro_lebensjahr(TPT, faktor)  # 70 Lebensjahre
            for tag in range(30):
                w.tick = tag * TPT
                gesundheit.system_gesundheit(w, random.Random(f"{faktor}:{versuch}:{tag}"))
            tote += sum(not b.lebendig for b in w.bewohner.values())
        toten[faktor] = tote
    assert toten[4] > 2.5 * toten[1] > 0  # viermal so viele Lebensjahre in derselben Zeit
