"""Bedürfnisse: Sättigung, Durst und Energie sinken mit der Zeit; Mangel schadet der Gesundheit.

Alle Werte laufen von 0 (schlecht) bis 100 (voll erfüllt). Raten gelten pro Stunde und werden
auf die Tick-Länge umgerechnet. Ob jemand schläft, entscheidet er selbst (siehe handeln.py).
"""

from __future__ import annotations

import random

from eden.simulation import arbeit, bauen, eingriffe, kinder
from eden.simulation.modell import Bewohner, Welt

# Änderung pro Stunde: (wach, schlafend)
RATEN = {
    "saettigung": (-1.5, -0.6),
    "durst": (-2.5, -1.0),
    "energie": (-4.0, 7.0),
}
# Gesundheitsverlust pro Stunde, solange ein Bedürfnis bei 0 liegt
# (Hunger tötet in etwa 3–4 Wochen, Durst in etwa 5 Tagen – siehe docs/entscheidungen.md)
SCHADEN_BEI_NULL = {"saettigung": 0.17, "durst": 1.2, "energie": 0.1}
HITZE_DURST = 0.5  # Dürre: Durst steigt wach um bis zu 50 % schneller
KAELTE_FAKTOR = 0.5  # Erholung im Schlaf, wenn es im Winter kein Brennholz gibt
ERHOLUNG = 0.2  # Gesundheitsgewinn pro Stunde, wenn alle Bedürfnisse über ERHOLUNG_AB liegen
ERHOLUNG_AB = 50.0

# Schwellen für Protokoll-Meldungen: (Bedürfnis, Schwelle, Text). Gemeldet wird nur beim
# Unterschreiten, nicht in jedem Tick.
SCHWELLEN = (
    ("saettigung", 25.0, "{name} hat Hunger."),
    ("saettigung", 0.0, "{name} hungert."),
    ("durst", 25.0, "{name} hat Durst."),
    ("durst", 0.0, "{name} verdurstet beinahe."),
    ("energie", 10.0, "{name} ist völlig erschöpft."),
    ("gesundheit", 50.0, "{name} ist geschwächt."),
    ("gesundheit", 20.0, "{name} ist schwer krank."),
)


def _begrenzen(wert: float) -> float:
    return round(min(max(wert, 0.0), 100.0), 3)


def aktualisiere(
    b: Bewohner, stunden: float, im_schlaf: bool, kalt: bool = False, hitze: float = 0.0,
    erholung: float = 1.0, verbrauch: float = 1.0,
) -> list[str]:
    """Bedürfnisse eines Bewohners um `stunden` fortschreiben; liefert neue Meldungen.

    `kalt`: Wer ohne Feuer im Winter schläft, erholt sich nur halb so gut.
    `hitze`: 0..1 (Dürre) – wer wach ist, bekommt bis zu 50 % schneller Durst.
    `erholung`: Faktor für die Energie im Schlaf (im Haus höher, siehe bauen.py).
    `verbrauch`: Faktor für Hunger und Durst (Kinder brauchen weniger, siehe kinder.py).
    """
    vorher = dict(b.beduerfnisse)
    werte = b.beduerfnisse
    for name, (wach, schlafend) in RATEN.items():
        rate = schlafend if im_schlaf else wach
        if im_schlaf and kalt and rate > 0:
            rate *= KAELTE_FAKTOR
        if im_schlaf and rate > 0:
            rate *= erholung
        if name == "durst" and not im_schlaf:
            rate *= 1 + HITZE_DURST * hitze
        if name in ("saettigung", "durst"):
            rate *= verbrauch
        werte[name] = _begrenzen(werte[name] + rate * stunden)

    schaden = sum(s for name, s in SCHADEN_BEI_NULL.items() if werte[name] <= 0.0)
    if schaden:
        werte["gesundheit"] = _begrenzen(werte["gesundheit"] - schaden / b.konstitution * stunden)
    elif werte["gesundheit"] > 0 and all(werte[name] > ERHOLUNG_AB for name in RATEN):
        werte["gesundheit"] = _begrenzen(werte["gesundheit"] + ERHOLUNG * stunden)

    return [
        text.format(name=b.name)
        for name, schwelle, text in SCHWELLEN
        if vorher[name] > schwelle >= werte[name]
    ]


def system_beduerfnisse(welt: Welt, zufall: random.Random) -> None:
    stunden = 24 / welt.ticks_pro_tag
    kalt = arbeit.ist_kalt(welt)
    hitze = eingriffe.duerre_staerke(welt)
    for b in welt.bewohner.values():
        if b.lebendig:
            ruht = b.taetigkeit in ("schlafen", "ruhen")
            gebaeude = bauen.drinnen(welt, b)  # im Gebäude: kein Frieren, Schatten
            schutz = gebaeude is not None and gebaeude.art in bauen.SCHLAFPLAETZE
            erholung = bauen.HAUS_ERHOLUNG if gebaeude is not None and gebaeude.art == "haus" else 1.0
            for text in aktualisiere(b, stunden, ruht, kalt and not schutz,
                                     0.0 if gebaeude is not None else hitze, erholung,
                                     kinder.verbrauch(welt, b)):
                welt.melde("beduerfnis", text, (b.id,))
