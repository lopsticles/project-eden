"""Gesundheit: Krankheiten, Arbeitsunfälle, Altersschwäche und Tod.

Der Tod ist endgültig. Ursachen: verdurstet, verhungert, Krankheit, Unfall, Altersschwäche.
Hunger und Durst selbst schaden über beduerfnisse.py; hier wird nur entschieden, wann jemand
daran stirbt und woran.
"""

from __future__ import annotations

import random

from eden.simulation import kalender
from eden.simulation.modell import Bewohner, Welt

# Krankheit: Schwere 0 (gesund) bis 100
KRANKHEIT_PRO_TAG = 0.0015  # Grundwahrscheinlichkeit je Bewohner und Tag (~10 Fälle/Jahr bei 20)
KRANKHEIT_START = (20.0, 60.0)  # Schwere bei Ausbruch
GENESUNG_PRO_STUNDE = 0.5  # wenn versorgt (Sättigung und Durst über 40)
GENESUNG_IN_RUHE = 0.5  # zusätzlich, wenn man ruht oder schläft
VERSCHLIMMERUNG_PRO_STUNDE = 0.3  # wenn unterversorgt
SCHADEN_JE_SCHWERE = 1.0  # Gesundheitsverlust pro Stunde bei Schwere 100
RUHEN_AB = 30.0  # ab dieser Schwere bleibt man am Lagerfeuer

# Unfälle bei gefährlicher Arbeit, je Arbeitsstunde
UNFALL_PRO_STUNDE = 0.0007  # ~1 Unfall im Jahr bei ~1500 gefährlichen Arbeitsstunden
GEFAEHRLICHE_ARBEIT = {"holzen": "beim Holzfällen", "steine": "im Steinbruch", "bauen": "beim Bauen"}
UNFALL_SCHADEN = (20.0, 60.0)

# Altersschwäche: Sterberisiko pro Jahr ab 50, verdoppelt sich alle 8 Jahre
ALTER_AB = 50
ALTER_RISIKO_MIT_50 = 0.01
ALTER_VERDOPPLUNG_JAHRE = 8


def leistung(b: Bewohner) -> float:
    """Wie viel jemand noch schafft (0.25 bis 1): Kranke und Geschwächte weniger."""
    gesund = b.beduerfnisse["gesundheit"] / 100
    return max(0.25, gesund * (1 - b.krankheit / 200))


def sterberisiko_alter_pro_jahr(alter: int) -> float:
    if alter < ALTER_AB:
        return 0.0
    return min(1.0, ALTER_RISIKO_MIT_50 * 2 ** ((alter - ALTER_AB) / ALTER_VERDOPPLUNG_JAHRE))


def stirbt(welt: Welt, b: Bewohner, ursache: str) -> None:
    b.lebendig = False
    b.todestick = welt.tick
    b.todesursache = ursache
    b.taetigkeit, b.ziel = "tot", None
    alter = kalender.alter(welt, b.geburtstick)
    texte = {
        "verdurstet": f"{b.name} ist verdurstet.",
        "verhungert": f"{b.name} ist verhungert.",
        "krankheit": f"{b.name} ist an einer Krankheit gestorben.",
        "unfall": f"{b.name} ist an den Folgen eines Unfalls gestorben.",
        "alter": f"{b.name} ist friedlich an Altersschwäche gestorben.",
    }
    welt.melde("tod", f"{texte.get(ursache, b.name + ' ist gestorben.')} ({alter} Jahre)",
               (b.id,), ursache=ursache, alter=alter)


def verunglueckt(welt: Welt, b: Bewohner, zufall: random.Random, arbeit: str, stunden: float) -> None:
    """Nach gefährlicher Arbeit aufrufen: würfelt, ob etwas passiert ist."""
    if arbeit not in GEFAEHRLICHE_ARBEIT:
        return
    risiko = UNFALL_PRO_STUNDE * stunden * (0.5 + b.persoenlichkeit.get("risikofreude", 0.5) * 1.0)
    if zufall.random() < risiko:
        schaden = zufall.uniform(*UNFALL_SCHADEN)
        b.beduerfnisse["gesundheit"] = max(0.0, b.beduerfnisse["gesundheit"] - schaden)
        b.krankheit = min(100.0, b.krankheit + schaden / 2)  # Wunde heilt wie eine Krankheit
        b.letzter_unfall = welt.tick
        welt.melde("unfall", f"{b.name} verletzt sich {GEFAEHRLICHE_ARBEIT[arbeit]}.", (b.id,),
                   schaden=round(schaden))


def _todesursache(welt: Welt, b: Bewohner) -> str:
    w = b.beduerfnisse
    if w["durst"] <= 0:
        return "verdurstet"
    if b.letzter_unfall is not None and welt.tick - b.letzter_unfall < 14 * welt.ticks_pro_tag:
        return "unfall"  # eine frische Verletzung war entscheidend, auch wenn er hungerte
    if w["saettigung"] <= 0:
        return "verhungert"
    return "krankheit"


def system_gesundheit(welt: Welt, zufall: random.Random) -> None:
    stunden = 24 / welt.ticks_pro_tag
    tagesbeginn = welt.tick % welt.ticks_pro_tag == 0
    for b in welt.bewohner.values():
        if not b.lebendig:
            continue
        # Zufallszahlen immer gleich viele ziehen, egal wie es dem Einzelnen geht.
        wurf_krankheit, wurf_schwere, wurf_alter = zufall.random(), zufall.random(), zufall.random()
        w = b.beduerfnisse

        # Krankheit: Verlauf
        if b.krankheit > 0:
            versorgt = w["saettigung"] > 40 and w["durst"] > 40
            if versorgt:
                ruhe = b.taetigkeit in ("schlafen", "ruhen")
                aenderung = -(GENESUNG_PRO_STUNDE + (GENESUNG_IN_RUHE if ruhe else 0.0))
            else:
                aenderung = VERSCHLIMMERUNG_PRO_STUNDE
            vorher = b.krankheit
            b.krankheit = round(min(100.0, max(0.0, b.krankheit + aenderung * stunden)), 3)
            w["gesundheit"] = max(0.0, w["gesundheit"] - b.krankheit / 100 * SCHADEN_JE_SCHWERE
                                  / b.konstitution * stunden)
            if vorher > 0 and b.krankheit == 0:
                welt.melde("krankheit", f"{b.name} ist wieder gesund.", (b.id,))

        if tagesbeginn:
            alter = kalender.alter(welt, b.geburtstick)
            # Krankheit: Ausbruch – Geschwächte und Ältere häufiger
            if b.krankheit == 0:
                anfaellig = ((1 + (100 - w["gesundheit"]) / 50) * (1 + max(0, alter - 40) / 20)
                             / b.konstitution)
                if wurf_krankheit < KRANKHEIT_PRO_TAG * anfaellig:
                    lo, hi = KRANKHEIT_START
                    b.krankheit = round(lo + (hi - lo) * wurf_schwere, 3)
                    welt.melde("krankheit", f"{b.name} ist krank geworden.", (b.id,))
            # Altersschwäche
            # Risiko je Lebensjahr; bei schnellerer Lebenszeit vergehen mehr Lebensjahre je Tag
            pro_tag = sterberisiko_alter_pro_jahr(alter) * welt.lebensjahre / kalender.TAGE_PRO_JAHR
            if wurf_alter < pro_tag:
                stirbt(welt, b, "alter")
                continue

        if w["gesundheit"] <= 0:
            stirbt(welt, b, _todesursache(welt, b))
