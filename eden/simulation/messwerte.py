"""Tägliche Messwerte für Statistiken (Bevölkerung, Vorräte, Zustand).

Wird jeden Tag um Mitternacht erhoben und mit der Welt gespeichert. Liest die Welt nur –
der Verlauf der Simulation bleibt davon unberührt.
"""

from __future__ import annotations

import math
import random

from eden.simulation import fertigkeiten, gesellschaft, kalender
from eden.simulation.modell import Welt


def messen(welt: Welt) -> dict[str, float]:
    lebend = [b for b in welt.bewohner.values() if b.lebendig]
    lager = next((o for o in welt.orte.values() if o.art == "lager"), None)
    vorrat = lager.vorrat if lager else {}

    def schnitt(name: str) -> float:
        return round(sum(b.beduerfnisse[name] for b in lebend) / len(lebend), 2) if lebend else 0.0

    return {
        "tick": welt.tick,
        "lebend": len(lebend),
        "verstorben": len(welt.bewohner) - len(lebend),
        "nahrung": round(vorrat.get("nahrung", 0.0), 1),
        "holz": round(vorrat.get("holz", 0.0), 1),
        "stein": round(vorrat.get("stein", 0.0), 1),
        "gesundheit": schnitt("gesundheit"),
        "gesundheit_min": round(min((b.beduerfnisse["gesundheit"] for b in lebend), default=0.0), 2),
        "saettigung": schnitt("saettigung"),
        "durst": schnitt("durst"),
        "energie": schnitt("energie"),
        "kranke": sum(b.krankheit > 0 for b in lebend),
        **gesellschaft.kennzahlen(welt),  # ab Phase 6.4
        **familien(welt, lebend),  # ab Phase 8
        **beliebtheit(welt),  # ab Version 1.1
    }


def beliebtheit(welt: Welt) -> dict[str, float]:
    """Je Lebendem `ansehen_<id>`: was die anderen im Schnitt von ihm halten (Zuneigung −1…1).
    Nur wer schon jemandem bekannt ist; so beginnt seine Linie erst, wenn es etwas zu zeigen gibt."""
    return {f"ansehen_{i}": a["zuneigung"] for i, a in gesellschaft.ansehen(welt).items() if a["kennen"]}


def familien(welt: Welt, lebend: list) -> dict[str, float]:
    alter = [kalender.alter(welt, b.geburtstick) for b in lebend]
    paare = {tuple(sorted((b.id, p))) for b in lebend for p in b.familie.get("partner", [])}
    koennen = [v for b in lebend if b.fertigkeiten for v in b.fertigkeiten.values()]
    return {
        "paare": len(paare),
        "kinder": sum(a < 14 for a in alter),
        "schwangere": sum("schwanger" in b.familie for b in lebend),
        "geboren": sum(bool(b.eltern) for b in welt.bewohner.values()),
        "alter_schnitt": round(sum(alter) / len(alter), 1) if alter else 0.0,
        # fsum: exakt, unabhängig von der Reihenfolge (nach dem Laden sind die Schlüssel sortiert –
        # mit dem Verlernen, Dez. 2026, wich ein Lauf mit Unterbrechungen sonst in der 3. Stelle ab)
        "koennen": round(math.fsum(koennen) / len(koennen), 3) if koennen else fertigkeiten.OHNE,
    }


def system_messwerte(welt: Welt, zufall: random.Random) -> None:
    if welt.tick % welt.ticks_pro_tag == 0:
        welt.neue_messwerte.append(messen(welt))
