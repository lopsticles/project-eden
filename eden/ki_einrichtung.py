"""Schaltet das Denken mit Sprachmodell zu, wenn eine Welt es braucht.

Gebraucht wird es, wenn [ki] standard nicht "regeln" ist oder ein Bewohner ein eigenes
Modell zugewiesen hat. Sonst läuft die Welt wie bisher allein nach Regeln.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, NamedTuple

from eden.simulation.denken import KEINE_KI, Denken
from eden.simulation.modell import Welt
from eden.simulation.schleife import STANDARD_SYSTEME, System, systeme_mit_ki
from eden.speicher import ki_lauf_vermerken


def ki_noetig(welt: Welt, config: dict[str, Any]) -> bool:
    standard = config.get("ki", {}).get("standard", KEINE_KI)
    return standard != KEINE_KI or any(
        b.lebendig and b.modell and b.modell != KEINE_KI for b in welt.bewohner.values())


class Ki(NamedTuple):
    systeme: tuple[System, ...]
    gateway: Any  # Gateway oder None (ohne KI)
    denken: Denken | None


def einrichten(welt: Welt, config: dict[str, Any], pfad: Path | str | None) -> Ki:
    """Systeme für die Schleife, Gateway und Denken (oder None). Gateway am Ende schliessen().

    Jeder Start wird mit Tick und KI-Einstellungen vermerkt (ki_laeufe) – das Nachspiel braucht
    das, um zu wissen, wer wann mit welchem Modell dachte.
    """
    ki = dict(config.get("ki", {}))
    if pfad is not None:
        ki_lauf_vermerken(pfad, welt.tick, str(ki.get("standard", KEINE_KI)), ki)
    if not ki_noetig(welt, config):
        return Ki(STANDARD_SYSTEME, None, None)
    from eden.gateway.gateway import Gateway  # nur laden, wenn gebraucht

    gateway = Gateway(config, protokoll=pfad)
    gateway.uhr = lambda: welt.tick
    denken = Denken(gateway, ki)
    modelle = {m for b in welt.bewohner.values() if b.lebendig and (m := denken.modell_fuer(b))}
    for modell, problem in gateway.vorbereiten(modelle).items():
        print(f"Hinweis KI ({modell}): {problem}", file=sys.stderr, flush=True)
    return Ki(systeme_mit_ki(denken), gateway, denken)
