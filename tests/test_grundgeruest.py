from pathlib import Path

from eden import __version__
from eden.__main__ import main
from eden.config import DEFAULTS, load_config


def test_version_gesetzt():
    assert __version__


def test_standardwerte_ohne_dateien(tmp_path: Path):
    assert load_config(tmp_path) == DEFAULTS


def test_lokale_datei_ueberschreibt(tmp_path: Path):
    (tmp_path / "config.toml").write_text('[welt]\nbewohner = 10\nname = "Test"\n')
    (tmp_path / "config.local.toml").write_text("[welt]\nbewohner = 12\n")
    config = load_config(tmp_path)
    assert config["welt"]["bewohner"] == 12
    assert config["welt"]["name"] == "Test"
    assert config["welt"]["startwert"] == DEFAULTS["welt"]["startwert"]


def test_standardwerte_bleiben_unveraendert(tmp_path: Path):
    (tmp_path / "config.toml").write_text("[welt]\nbewohner = 3\n")
    load_config(tmp_path)
    assert DEFAULTS["welt"]["bewohner"] == 20


def test_info_befehl(capsys):
    assert main(["info"]) == 0
    assert "PROJECT EDEN" in capsys.readouterr().out
