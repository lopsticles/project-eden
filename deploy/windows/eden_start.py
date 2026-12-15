"""Einstieg für Eden.exe (Windows-Paket, Phase 10.4 – gebaut mit PyInstaller, siehe pakete.yml).

Doppelklick ohne Angaben: Startseite (`eden start`). Mit Angaben wie die Kommandozeile:
`Eden.exe status`, `Eden.exe server --host 0.0.0.0` …
Einstellungen und Welten liegen neben Eden.exe (config.toml, config.local.toml, data/).
"""

import os
import sys
import traceback
from pathlib import Path


def ausfuehren() -> int:
    if getattr(sys, "frozen", False):  # als Eden.exe: im eigenen Ordner arbeiten, egal von wo gestartet
        os.chdir(Path(sys.executable).parent)
    from eden.__main__ import main

    return main(sys.argv[1:] or ["start"])


if __name__ == "__main__":
    doppelklick = len(sys.argv) == 1
    try:
        code = ausfuehren()
    except Exception:  # noqa: BLE001 – beim Doppelklick sonst nur ein kurz aufblitzendes Fenster
        traceback.print_exc()
        code = 1
    if doppelklick and code:
        input("\nEden wurde mit einem Fehler beendet (siehe oben). Enter drücken zum Schließen …")
    sys.exit(code)
