"""3D-Ansicht holen: Der Godot-Web-Export liegt fertig gebaut im Git-Zweig `ansicht-3d`.

GitHub Actions baut ihn bei jeder Änderung unter `godot/` neu (.github/workflows/ansicht-3d.yml) und
überschreibt den Zweig dabei – so wächst das Repository nicht mit jedem Bau. Wer das Repository
geklont hat, braucht also weder Godot noch die Exportvorlagen: `eden ansicht holen` genügt.
"""

from __future__ import annotations

import io
import shutil
import subprocess
import tarfile
from pathlib import Path

ZWEIG = "ansicht-3d"
REPO = Path(__file__).resolve().parents[2]  # Wurzel des geklonten Repositorys
ZIEL = Path(__file__).parent / "web3d"  # von hier liefert der Server die 3D-Ansicht aus (/3d/)


class HolenFehler(RuntimeError):
    pass


def _git(*args: str, repo: Path, binaer: bool = False) -> bytes | str:
    try:
        ergebnis = subprocess.run(["git", *args], cwd=repo, capture_output=True, check=True,
                                  text=not binaer)
    except FileNotFoundError as fehler:
        raise HolenFehler("git ist nicht installiert.") from fehler
    except subprocess.CalledProcessError as fehler:
        meldung = fehler.stderr.decode(errors="replace") if binaer else fehler.stderr
        raise HolenFehler(f"git {args[0]} fehlgeschlagen: {meldung.strip()}") from fehler
    return ergebnis.stdout


def holen(ziel: Path, repo: Path = REPO, quelle: str = "origin") -> str:
    """Holt den gebauten Export aus `quelle` (Remote-Name, Adresse oder Pfad) nach `ziel`.

    Gibt eine Zeile zum Stand zurück (Commit, Datum, Nachricht). Das alte Verzeichnis wird erst
    ersetzt, wenn der neue Stand vollständig ausgepackt ist.
    """
    if not (repo / ".git").exists():
        raise HolenFehler(f"{repo} ist kein Git-Repository – den Zweig '{ZWEIG}' als ZIP von GitHub "
                          f"laden und nach {ziel} entpacken.")
    _git("fetch", "--depth", "1", quelle, ZWEIG, repo=repo)
    archiv = _git("archive", "--format=tar", "FETCH_HEAD", repo=repo, binaer=True)
    stand = str(_git("log", "-1", "--format=%h vom %cs: %s", "FETCH_HEAD", repo=repo)).strip()

    neu = ziel.with_name(ziel.name + ".neu")
    shutil.rmtree(neu, ignore_errors=True)
    neu.mkdir(parents=True)
    _auspacken(archiv, neu)
    if not (neu / "index.html").is_file():
        shutil.rmtree(neu)
        raise HolenFehler(f"Im Zweig '{ZWEIG}' fehlt index.html – Bau prüfen (GitHub → Actions).")
    shutil.rmtree(ziel, ignore_errors=True)
    neu.rename(ziel)
    return stand


def _auspacken(archiv: bytes, ziel: Path) -> None:
    """Nur gewöhnliche Dateien und Ordner innerhalb von `ziel` (tarfile-Filter fehlt vor Python 3.11.4)."""
    basis = ziel.resolve()
    with tarfile.open(fileobj=io.BytesIO(archiv)) as tar:
        for eintrag in tar.getmembers():
            pfad = (basis / eintrag.name).resolve()
            if not pfad.is_relative_to(basis):
                raise HolenFehler(f"Unerlaubter Pfad im Archiv: {eintrag.name}")
            if eintrag.isdir():
                pfad.mkdir(parents=True, exist_ok=True)
            elif eintrag.isfile():
                pfad.parent.mkdir(parents=True, exist_ok=True)
                quelle = tar.extractfile(eintrag)
                assert quelle is not None
                pfad.write_bytes(quelle.read())
