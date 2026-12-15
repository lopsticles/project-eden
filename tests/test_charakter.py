"""Charakter und Berufe aus Taten (Dez. 2026)."""

from eden.config import DEFAULTS
from eden.simulation import charakter, denken, fertigkeiten, kalender
from eden.simulation.erschaffung import neue_welt
from eden.simulation.modell import ZUEGE, Ereignis

BERTA, ALRIK, CEDRIC = 6, 17, 1


def welt():
    w = neue_welt(DEFAULTS["welt"])
    w.neue_ereignisse.clear()
    return w


def stunde(w, taetigkeiten, standard="frei"):
    """Eine Stunde: alle tun `standard`, die genannten etwas anderes."""
    for b in w.bewohner.values():
        b.taetigkeit = taetigkeiten.get(b.id, standard)
    charakter.system_charakter(w, None)
    w.tick += 1


def test_start_fast_gleich():
    w = neue_welt({**DEFAULTS["welt"], "startwert": 99})
    for b in w.bewohner.values():
        assert all(0.45 <= b.persoenlichkeit[z] <= 0.55 for z in ZUEGE)
        basis = fertigkeiten.START_SCHNITT + fertigkeiten.START_JE_JAHR * (kalender.alter(w, b.geburtstick) - 28)
        assert all(abs(v - basis) <= 0.05 + 1e-9 for v in b.fertigkeiten.values())


def test_fleiss_waechst_nur_im_vergleich_mit_den_anderen():
    w = welt()
    w.tick = 5 * w.ticks_pro_tag + charakter.PRUEF_STUNDE + 1
    vorher = {i: dict(b.persoenlichkeit) for i, b in w.bewohner.items()}
    for _ in range(w.ticks_pro_tag - 1):  # Berta hackt Holz, alle anderen tun nichts
        stunde(w, {BERTA: "holzen"})
    stunde(w, {})  # Prüfstunde
    berta, alrik = w.bewohner[BERTA], w.bewohner[ALRIK]
    assert berta.persoenlichkeit["fleiss"] > vorher[BERTA]["fleiss"]
    assert alrik.persoenlichkeit["fleiss"] == vorher[ALRIK]["fleiss"]  # im Median: bleibt
    # wo alle gleich viel taten, ändert sich nichts
    assert berta.persoenlichkeit["offenheit"] == vorher[BERTA]["offenheit"]
    assert berta.persoenlichkeit["fleiss"] - vorher[BERTA]["fleiss"] < 0.01  # kleiner Schritt


def test_wer_weniger_tut_als_die_meisten_sinkt():
    w = welt()
    w.tick = 5 * w.ticks_pro_tag + charakter.PRUEF_STUNDE + 1
    vorher = w.bewohner[ALRIK].persoenlichkeit["fleiss"]
    for _ in range(w.ticks_pro_tag):
        stunde(w, {ALRIK: "frei"}, standard="holzen")
    assert w.bewohner[ALRIK].persoenlichkeit["fleiss"] < vorher


def test_alle_gleich_dann_bleibt_alles():
    w = welt()
    w.tick = 5 * w.ticks_pro_tag + charakter.PRUEF_STUNDE + 1
    vorher = {i: dict(b.persoenlichkeit) for i, b in w.bewohner.items()}
    for _ in range(w.ticks_pro_tag):
        stunde(w, {}, standard="holzen")
    assert {i: b.persoenlichkeit for i, b in w.bewohner.items()} == vorher


def test_geben_und_einbrechen():
    w = welt()
    w.tick = 5 * w.ticks_pro_tag + charakter.PRUEF_STUNDE + 1
    vorher = {i: dict(b.persoenlichkeit) for i, b in w.bewohner.items()}
    for h in range(w.ticks_pro_tag):
        if h == 3:
            w.neue_ereignisse += [Ereignis(tick=w.tick, art="geben", text="", beteiligte=(BERTA, ALRIK)),
                                  Ereignis(tick=w.tick, art="einbruch", text="", beteiligte=(CEDRIC,))]
        stunde(w, {})
    assert w.bewohner[BERTA].persoenlichkeit["vertraeglichkeit"] > vorher[BERTA]["vertraeglichkeit"]
    assert w.bewohner[CEDRIC].persoenlichkeit["vertraeglichkeit"] < vorher[CEDRIC]["vertraeglichkeit"]
    assert w.bewohner[CEDRIC].persoenlichkeit["risikofreude"] > vorher[CEDRIC]["risikofreude"]
    assert w.bewohner[ALRIK].persoenlichkeit["vertraeglichkeit"] == vorher[ALRIK]["vertraeglichkeit"]  # Unbeteiligte bleiben


def test_beruf_entsteht_und_vergeht():
    w = welt()
    w.tick = 5 * w.ticks_pro_tag + charakter.PRUEF_STUNDE + 1
    berta = w.bewohner[BERTA]
    assert charakter.beruf(w, berta) is None and charakter.beruf_text(w, berta) == ""
    tage = 0
    while charakter.beruf(w, berta) is None:
        for _ in range(w.ticks_pro_tag):
            stunde(w, {BERTA: "holzen" if w.tick % w.ticks_pro_tag < 14 else "frei"})
        tage += 1
        assert tage < 40
    assert tage > 5  # nicht schon nach ein paar Tagen
    assert charakter.beruf(w, berta) == "Holzfällerin"
    assert "Holzfällerin" in charakter.beruf_text(w, berta)
    assert "Berta Holzfällerin" in charakter.berufe_text(w, w.bewohner[ALRIK])
    assert "Berta" not in charakter.berufe_text(w, berta)
    nutzer = denken.tagesplan_anfrage(w, berta).nachrichten[1]["content"]
    assert "Im Dorf giltst du als Holzfällerin" in nutzer
    for _ in range(40):  # wechselt zum Feld
        for _ in range(w.ticks_pro_tag):
            stunde(w, {BERTA: "ernten" if w.tick % w.ticks_pro_tag < 14 else "frei"})
    assert charakter.beruf(w, berta) == "Bäuerin"


def test_gespeichert(tmp_path):
    from eden.speicher import laden, speichern
    w = welt()
    w.tick = 5 * w.ticks_pro_tag + charakter.PRUEF_STUNDE + 1
    for _ in range(w.ticks_pro_tag):
        stunde(w, {BERTA: "holzen"})
    speichern(w, tmp_path / "w.db")
    geladen = laden(tmp_path / "w.db")
    assert geladen.aufzeichnungen["charakter"][str(BERTA)]["arbeit"]["holz"] > 0
    assert geladen.bewohner[BERTA].persoenlichkeit == w.bewohner[BERTA].persoenlichkeit


def test_richtung_der_letzten_aenderung():
    w = welt()
    w.tick = 5 * w.ticks_pro_tag + charakter.PRUEF_STUNDE + 1
    for _ in range(w.ticks_pro_tag):  # Alrik tut nichts, alle anderen hacken Holz
        stunde(w, {ALRIK: "frei"}, standard="holzen")
    w.bewohner[BERTA].fertigkeiten["holz"] += 0.01  # Übung
    for _ in range(w.ticks_pro_tag):  # nächster Tag: alle gleich – nichts ändert sich, Richtung bleibt
        stunde(w, {}, standard="frei")
    alrik, berta = charakter.richtungen(w, w.bewohner[ALRIK]), charakter.richtungen(w, w.bewohner[BERTA])
    assert alrik["persoenlichkeit"]["fleiss"] == -1  # tat weniger als die meisten
    assert "fleiss" not in berta["persoenlichkeit"]  # im Median: nie geändert, kein Pfeil
    assert berta["fertigkeiten"]["holz"] == 1  # geübt
    assert all(r == -1 for f, r in berta["fertigkeiten"].items() if f != "holz")  # ohne Übung: lässt nach


def test_fertigkeit_laesst_ohne_uebung_nach():
    w = welt()
    w.tick = 5 * w.ticks_pro_tag + charakter.PRUEF_STUNDE + 1
    berta = w.bewohner[BERTA]
    vorher = dict(berta.fertigkeiten)
    for _ in range(w.ticks_pro_tag):  # Berta hackt Holz, sonst nichts
        stunde(w, {BERTA: "holzen"})
    assert berta.fertigkeiten["stein"] == round(vorher["stein"] * (1 - fertigkeiten.VERLERNEN_JE_TAG), 4)
    assert berta.fertigkeiten["holz"] >= vorher["holz"]  # geübt: nichts verloren
    r = charakter.richtungen(w, berta)["fertigkeiten"]
    assert r["stein"] == -1 and r.get("holz") != -1
