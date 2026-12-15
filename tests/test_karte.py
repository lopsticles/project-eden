from collections import deque
from pathlib import Path

import pytest

from eden.__main__ import main
from eden.config import DEFAULTS
from eden.simulation import karte as k
from eden.simulation.erschaffung import neue_welt
from eden.simulation.schleife import Simulation
from eden.speicher import laden, speichern

STARTWERTE = (1, 2, 3, 42, 4711, 99999)


def welt(startwert: int = 4711):
    return neue_welt({**DEFAULTS["welt"], "startwert": startwert})


def erreichbar(karte: list[str], start: tuple[int, int]) -> set[tuple[int, int]]:
    """Alle Felder, die man von start aus zu Fuß erreicht."""
    gesehen, offen = {start}, deque([start])
    while offen:
        x, y = offen.popleft()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if (nx, ny) not in gesehen and k.ist_begehbar(karte, nx, ny):
                gesehen.add((nx, ny))
                offen.append((nx, ny))
    return gesehen


def test_gleicher_startwert_gleiche_karte():
    assert welt().karte == welt().karte
    assert welt(1).karte != welt(2).karte


@pytest.mark.parametrize("startwert", STARTWERTE)
def test_karte_vollstaendig(startwert):
    w = welt(startwert)
    assert len(w.karte) == w.hoehe and all(len(z) == w.breite for z in w.karte)
    assert set("".join(w.karte)) <= set(k.GELAENDE_NAMEN)
    # Der Fluss läuft durch jede Zeile; beide Uferwege haben je eine Brücke.
    assert all(k.FLUSS in z or k.BRUECKE in z for z in w.karte)
    assert [z.count(k.BRUECKE) for z in w.karte if k.BRUECKE in z] == [2, 2]


@pytest.mark.parametrize("startwert", STARTWERTE)
def test_alle_orte_vorhanden_und_erreichbar(startwert):
    w = welt(startwert)
    arten = sorted(o.art for o in w.orte.values())
    assert arten == ["brunnen", "feld", "feld", "holzplatz", "lager", "ostufer", "schlafplatz", "steinbruch"]
    brunnen = next(o for o in w.orte.values() if o.art == "brunnen")
    vom_dorf = erreichbar(w.karte, (brunnen.x, brunnen.y))
    for o in w.orte.values():
        assert (o.x, o.y) in vom_dorf, f"{o.name} nicht erreichbar"
    # Über die Brücke erreicht man auch das andere Ufer.
    assert any(x > w.karte[y].index(k.FLUSS) + 2 for x, y in vom_dorf if k.FLUSS in w.karte[y])


def test_bewohner_starten_auf_begehbarem_gelaende():
    for startwert in STARTWERTE:
        w = welt(startwert)
        assert all(k.ist_begehbar(w.karte, b.x, b.y) for b in w.bewohner.values())


def test_niemand_laeuft_ins_wasser():
    sim = Simulation(welt())
    for _ in range(60):
        sim.laufen(24)
        assert all(k.ist_begehbar(sim.welt.karte, b.x, b.y) for b in sim.welt.bewohner.values())


def test_karte_und_orte_werden_gespeichert(tmp_path: Path):
    w = welt()
    speichern(w, tmp_path / "w.db")
    geladen = laden(tmp_path / "w.db")
    assert geladen.karte == w.karte and geladen.orte == w.orte


def test_karte_befehl(tmp_path: Path, capsys):
    db = str(tmp_path / "w.db")
    main(["neu", "--datei", db])
    capsys.readouterr()
    assert main(["karte", "--datei", db, "--farbe", "nie"]) == 0
    ausgabe = capsys.readouterr().out
    assert "@" in ausgabe and "B" in ausgabe and k.FLUSS in ausgabe
    assert "\033[" not in ausgabe
