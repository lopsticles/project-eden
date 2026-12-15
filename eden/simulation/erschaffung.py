"""Erschaffung einer neuen Welt aus einem Startwert.

Gleicher Startwert und gleiche Einstellungen ergeben immer exakt dieselbe Startwelt.
"""

from __future__ import annotations

import random
from typing import Any

from eden.simulation import fertigkeiten
from eden.simulation.kalender import lebensjahre_pruefen, ticks_pro_lebensjahr
from eden.simulation.karte import erzeuge_karte, ist_begehbar
from eden.simulation.modell import BEDUERFNISSE, ZUEGE, Bewohner, Welt
from eden.simulation.namen import MAENNLICH, WEIBLICH

KARTEN_BREITE = 64
KARTEN_HOEHE = 64
STARTALTER_JAHRE = (16, 40)
KONSTITUTION = (0.8, 1.2)
PERSOENLICHKEIT_STREUUNG = 0.05  # um 0,5
# Startlager = „Vorjahresernte“: reicht bis zur ersten eigenen Ernte im Herbst.
STARTVORRAT = {"nahrung": 3500.0, "holz": 200.0, "stein": 0.0}


def neue_welt(welt_config: dict[str, Any], *, klassische_karte: bool = False) -> Welt:
    """Eine Startwelt nach den Einstellungen im Abschnitt [welt] erzeugen."""
    startwert = int(welt_config["startwert"])
    anzahl = int(welt_config["bewohner"])
    ticks_pro_tag = int(welt_config["ticks_pro_tag"])
    lebensjahre = lebensjahre_pruefen(welt_config.get("lebensjahre_pro_jahr", 1), ticks_pro_tag)
    if anzahl > len(WEIBLICH) + len(MAENNLICH):
        raise ValueError(f"Höchstens {len(WEIBLICH) + len(MAENNLICH)} Startbewohner möglich")

    # Eigener Zufallsgenerator nur für die Erschaffung, unabhängig vom späteren Lauf.
    zufall = random.Random(f"erschaffung:{startwert}")
    welt = Welt(
        name=str(welt_config["name"]),
        startwert=startwert,
        ticks_pro_tag=ticks_pro_tag,
        breite=KARTEN_BREITE,
        hoehe=KARTEN_HOEHE,
        lebensjahre=lebensjahre,
    )
    welt.karte, welt.orte, (mitte_x, mitte_y) = erzeuge_karte(
        startwert, KARTEN_BREITE, KARTEN_HOEHE, klassisch=klassische_karte)
    for ort in welt.orte.values():
        if ort.art == "lager":
            ort.vorrat.update(STARTVORRAT)
        elif ort.art == "feld":
            ort.vorrat.update(aussaat=0.0, ertrag=0.0, geerntet_gemeldet=0)

    # Ausgeglichenes Geschlechterverhältnis, Reihenfolge zufällig.
    geschlechter = ["w" if i % 2 == 0 else "m" for i in range(anzahl)]
    zufall.shuffle(geschlechter)
    namen = {"w": zufall.sample(WEIBLICH, len(WEIBLICH)), "m": zufall.sample(MAENNLICH, len(MAENNLICH))}

    # Alle starten unter gleichen Bedingungen: gleiche Bedürfnisse, nahe der Dorfmitte.
    pro_jahr = ticks_pro_lebensjahr(ticks_pro_tag, lebensjahre)
    for nummer, geschlecht in enumerate(geschlechter, start=1):
        alter_jahre = zufall.randint(*STARTALTER_JAHRE)
        while True:  # nur auf begehbarem Gelände absetzen
            x = round(mitte_x + 0.5 + zufall.uniform(-6, 6), 2)
            y = round(mitte_y + 0.5 + zufall.uniform(-6, 6), 2)
            if ist_begehbar(welt.karte, x, y):
                break
        welt.bewohner[nummer] = Bewohner(
            id=nummer,
            name=namen[geschlecht].pop(),
            geschlecht=geschlecht,
            geburtstick=-alter_jahre * pro_jahr - zufall.randrange(pro_jahr),
            x=x,
            y=y,
            beduerfnisse={b: 100.0 for b in BEDUERFNISSE},
            # fast gleich – Unterschiede entstehen aus Taten (charakter.py, Dez. 2026; vorher 0 bis 1)
            persoenlichkeit={z: round(0.5 + (zufall.random() - 0.5) * 2 * PERSOENLICHKEIT_STREUUNG, 3) for z in ZUEGE},
        )
        welt.bewohner[nummer].konstitution = round(zufall.uniform(*KONSTITUTION), 3)

    fertigkeiten.startwerte(welt, startwert)  # eigener Zufall: die übrige Startwelt bleibt gleich
    welt.melde("welt_erschaffen", f"Die Welt {welt.name} entsteht mit {anzahl} Bewohnern.",
               startwert=startwert)
    return welt
