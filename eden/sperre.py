"""Schreibsperre für eine Welt: Immer nur ein Prozess darf eine Welt verändern.

Genutzt wird die Dateisperre des Betriebssystems (fcntl unter Linux/macOS, msvcrt unter
Windows) auf `<welt>.db.sperre`. Stürzt der Prozess ab, gibt das Betriebssystem die Sperre
automatisch frei – es bleiben keine „verwaisten“ Sperren zurück.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from types import TracebackType
from typing import Self

# Windows sperrt Byte-Bereiche, die dann auch nicht lesbar sind. Wir sperren ein Byte weit
# hinter dem Text, damit der Name des Inhabers lesbar bleibt (erlaubt auch hinter Dateiende).
_WINDOWS_SPERRBYTE = 1 << 20


class WeltGesperrt(Exception):
    pass


class Schreibsperre:
    def __init__(self, weltpfad: Path | str, wer: str = "") -> None:
        self.pfad = Path(str(weltpfad) + ".sperre")
        self.wer = wer or f"Prozess {os.getpid()}"
        self._datei = None

    @property
    def gehalten(self) -> bool:
        return self._datei is not None

    def erwerben(self) -> None:
        self.pfad.parent.mkdir(parents=True, exist_ok=True)
        datei = open(self.pfad, "a+", encoding="utf-8")  # noqa: SIM115 – bleibt offen, solange gesperrt
        try:
            if sys.platform == "win32":
                import msvcrt

                datei.seek(_WINDOWS_SPERRBYTE)
                msvcrt.locking(datei.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(datei.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            try:
                datei.seek(0)
                inhaber = datei.read().strip() or "ein anderer Prozess"
            except OSError:
                inhaber = "ein anderer Prozess"
            datei.close()
            raise WeltGesperrt(
                f"Die Welt wird gerade von {inhaber} verändert. "
                "Bitte dort steuern oder ihn zuerst beenden."
            ) from None
        datei.seek(0)
        datei.truncate()
        datei.write(self.wer)
        datei.flush()
        self._datei = datei

    def freigeben(self) -> None:
        if self._datei is None:
            return
        try:
            if sys.platform == "win32":
                import msvcrt

                self._datei.seek(_WINDOWS_SPERRBYTE)
                msvcrt.locking(self._datei.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(self._datei.fileno(), fcntl.LOCK_UN)
        finally:
            self._datei.close()
            self._datei = None

    def __enter__(self) -> Self:
        self.erwerben()
        return self

    def __exit__(self, typ: type[BaseException] | None, wert: BaseException | None,
                 spur: TracebackType | None) -> None:
        self.freigeben()
