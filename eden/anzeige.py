"""Anzeigehilfen, die Kommandozeile und Web-Oberfläche gemeinsam nutzen.

So steht im Terminal und im Browser für denselben Bewohner immer derselbe Text.
"""

from __future__ import annotations

from eden.simulation.modell import Bewohner

ANZEIGE = {
    "saettigung": "Sättigung", "durst": "Durst", "energie": "Energie", "gesundheit": "Gesundheit",
    "offenheit": "Offenheit", "vertraeglichkeit": "Verträglichkeit", "fleiss": "Fleiß",
    "risikofreude": "Risikofreude",
}

TODESURSACHEN = {"verdurstet": "verdurstet", "verhungert": "verhungert", "krankheit": "Krankheit",
                 "unfall": "Unfall", "alter": "Altersschwäche"}


def todesursache(b: Bewohner) -> str:
    return TODESURSACHEN.get(b.todesursache or "", b.todesursache or "unbekannt")


def zustand(b: Bewohner) -> str:
    """Kurzbeschreibung wie „krank, hungrig“ oder „gut“."""
    if not b.lebendig:
        return f"verstorben ({todesursache(b)})"
    w = b.beduerfnisse
    probleme = [text for bedarf, grenze, text in (
        ("gesundheit", 20, "schwer krank"), ("gesundheit", 50, "geschwächt"),
        ("durst", 25, "durstig"), ("saettigung", 25, "hungrig"), ("energie", 10, "erschöpft"),
    ) if w[bedarf] <= grenze]
    if "schwer krank" in probleme:
        probleme.remove("geschwächt")
    if b.krankheit > 0:
        probleme.insert(0, "krank" if b.krankheit < 50 else "sehr krank")
    return ", ".join(probleme) or "gut"
