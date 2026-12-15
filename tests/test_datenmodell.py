from pathlib import Path

import pytest

from eden.config import DEFAULTS
from eden.simulation.erschaffung import neue_welt
from eden.simulation.modell import BEDUERFNISSE
from eden.speicher import SpeicherFehler, ereignisse_lesen, laden, speichern


def config(**aenderungen):
    return {**DEFAULTS["welt"], **aenderungen}


def test_gleicher_startwert_gleiche_welt():
    assert neue_welt(config()) == neue_welt(config())


def test_anderer_startwert_andere_welt():
    assert neue_welt(config(startwert=1)).bewohner != neue_welt(config(startwert=2)).bewohner


def test_startbedingungen_gleich():
    welt = neue_welt(config(bewohner=20))
    assert len(welt.bewohner) == 20
    assert len({b.name for b in welt.bewohner.values()}) == 20
    for b in welt.bewohner.values():
        assert b.beduerfnisse == {name: 100.0 for name in BEDUERFNISSE}
        assert 0 <= b.x <= welt.breite and 0 <= b.y <= welt.hoehe
    geschlechter = [b.geschlecht for b in welt.bewohner.values()]
    assert geschlechter.count("w") == geschlechter.count("m") == 10


def test_zu_viele_bewohner():
    with pytest.raises(ValueError):
        neue_welt(config(bewohner=999))


def test_speichern_und_identisch_laden(tmp_path: Path):
    pfad = tmp_path / "welt.db"
    welt = neue_welt(config())
    speichern(welt, pfad)
    geladen = laden(pfad)
    assert geladen == welt  # neue_ereignisse ist nach dem Speichern auf beiden Seiten leer


def test_ereignisse_werden_angehaengt(tmp_path: Path):
    pfad = tmp_path / "welt.db"
    welt = neue_welt(config())
    speichern(welt, pfad)
    welt.tick = 5
    welt.melde("test", "Berta holt Wasser", (1,), menge=2)
    speichern(welt, pfad)
    protokoll = list(ereignisse_lesen(pfad))
    assert [e.art for e in protokoll] == ["welt_erschaffen", "test"]
    assert protokoll[1].tick == 5 and protokoll[1].beteiligte == (1,)
    assert protokoll[1].daten == {"menge": 2}
    assert [e.art for e in ereignisse_lesen(pfad, ab_tick=1)] == ["test"]


def test_aenderungen_ueberleben_neues_speichern(tmp_path: Path):
    pfad = tmp_path / "welt.db"
    welt = neue_welt(config())
    speichern(welt, pfad)
    welt.bewohner[1].beduerfnisse["saettigung"] = 42.5
    welt.bewohner[2].lebendig = False
    welt.tick = 100
    speichern(welt, pfad)
    assert laden(pfad) == welt


def test_fremde_welt_nicht_ueberschreiben(tmp_path: Path):
    pfad = tmp_path / "welt.db"
    speichern(neue_welt(config(startwert=1)), pfad)
    with pytest.raises(SpeicherFehler):
        speichern(neue_welt(config(startwert=2)), pfad)


def test_fehlende_datei(tmp_path: Path):
    with pytest.raises(SpeicherFehler):
        laden(tmp_path / "gibtsnicht.db")
