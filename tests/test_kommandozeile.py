from pathlib import Path

from eden.__main__ import main
from eden.config import DEFAULTS
from eden.simulation.erschaffung import neue_welt
from eden.simulation.schleife import Simulation
from eden.speicher import laden


def eden(*args: str) -> int:
    return main(list(args))


def test_neu_und_status(tmp_path: Path, capsys):
    db = str(tmp_path / "w.db")
    assert eden("neu", "--datei", db, "--bewohner", "6", "--name", "Testdorf") == 0
    assert eden("status", "--datei", db) == 0
    ausgabe = capsys.readouterr().out
    assert "Testdorf" in ausgabe and "6 lebend" in ausgabe


def test_neu_ueberschreibt_nicht_ohne_erlaubnis(tmp_path: Path):
    db = str(tmp_path / "w.db")
    assert eden("neu", "--datei", db) == 0
    assert eden("neu", "--datei", db) == 1
    assert eden("neu", "--datei", db, "--startwert", "9", "--ueberschreiben") == 0
    assert laden(db).startwert == 9


def test_lauf_entspricht_direktem_lauf(tmp_path: Path):
    db = str(tmp_path / "w.db")
    eden("neu", "--datei", db)
    assert eden("lauf", "--datei", db, "--tage", "2", "--stunden", "5") == 0
    direkt = Simulation(neue_welt(DEFAULTS["welt"]))
    direkt.laufen(2 * 24 + 5, tmp_path / "direkt.db")
    assert laden(db) == laden(tmp_path / "direkt.db")


def test_lauf_ohne_dauer(tmp_path: Path):
    db = str(tmp_path / "w.db")
    eden("neu", "--datei", db)
    assert eden("lauf", "--datei", db) == 1


def test_ohne_welt_freundlicher_fehler(tmp_path: Path, capsys):
    assert eden("status", "--datei", str(tmp_path / "fehlt.db")) == 1
    assert "eden neu" in capsys.readouterr().err


def test_bewohner_und_protokoll(tmp_path: Path, capsys):
    db = str(tmp_path / "w.db")
    eden("neu", "--datei", db)
    eden("lauf", "--datei", db, "--jahre", "1")
    capsys.readouterr()
    assert eden("bewohner", "--datei", db) == 0
    assert eden("bewohner", "--datei", db, "1") == 0
    assert eden("bewohner", "--datei", db, "999") == 1
    assert eden("protokoll", "--datei", db, "--art", "jahreszeit", "--letzte", "0") == 0
    ausgabe = capsys.readouterr().out
    assert "Persönlichkeit" in ausgabe
    assert ausgabe.count("beginnt.") == 4  # die vier Jahreszeiten von Jahr 1


def test_anhalten_zwischen_ticks():
    sim = Simulation(neue_welt(DEFAULTS["welt"]))
    zaehler = iter(range(100))
    ausgefuehrt = sim.laufen(100, anhalten=lambda: next(zaehler) >= 10)
    assert ausgefuehrt == 10 and sim.welt.tick == 10


def test_konsole_ohne_utf8_stuerzt_nicht_ab(monkeypatch):
    """Wunsch vom Windows-PC (02.12.2026): cp1252-Konsole und „→“ in der Ausgabe."""
    import io
    import sys

    from eden.__main__ import _konsole_vertraeglich

    puffer = io.BytesIO()
    konsole = io.TextIOWrapper(puffer, encoding="cp1252")
    monkeypatch.setattr(sys, "stdout", konsole)
    _konsole_vertraeglich()
    print("geholt → fertig")
    konsole.flush()
    assert puffer.getvalue().decode("cp1252").strip() == "geholt ? fertig"
