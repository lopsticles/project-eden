"""Die Zeitschleife: lässt die Welt Tick für Tick weiterlaufen.

Jeder Tick bekommt einen eigenen Zufallsgenerator, abgeleitet aus Startwert und Tick-Nummer.
Dadurch ist der Verlauf vollständig wiederholbar – auch nach Speichern, Abbrechen und
Fortsetzen –, ohne dass ein Zufallszustand gespeichert werden muss.

Die eigentlichen Weltregeln sind „Systeme“: Funktionen, die pro Tick nacheinander
aufgerufen werden und die Welt verändern dürfen. Ab Phase 2 kommen Hunger, Arbeit usw. hinzu.
"""

from __future__ import annotations

import random
from collections.abc import Callable, Sequence
from pathlib import Path

from eden.simulation import dorfleben, kalender
from eden.simulation.anblick import system_anblick
from eden.simulation.arbeit import system_wirtschaftsjahr
from eden.simulation.bauen import system_aufbewahren, system_bauten, system_verfall
from eden.simulation.beduerfnisse import system_beduerfnisse
from eden.simulation.charakter import system_charakter
from eden.simulation.eingriffe import system_lage
from eden.simulation.entdeckungen import system_entdecken
from eden.simulation.gesundheit import system_gesundheit
from eden.simulation.handeln import system_handeln
from eden.simulation.handwerk import system_schenken
from eden.simulation.kinder import system_kinder
from eden.simulation.lagerbuch import system_lagerbuch
from eden.simulation.messwerte import system_messwerte
from eden.simulation.miteinander import system_miteinander
from eden.simulation.modell import Welt
from eden.simulation.rueckblick import system_verblassen
from eden.simulation.tagesgeschehen import system_tagesgeschehen

System = Callable[[Welt, random.Random], None]


def zufall_fuer_tick(welt: Welt) -> random.Random:
    return random.Random(f"lauf:{welt.startwert}:{welt.tick}")


# --- Systeme ---------------------------------------------------------------------------------


def system_kalender(welt: Welt, zufall: random.Random) -> None:
    """Neue Jahre und Jahreszeiten ins Protokoll schreiben."""
    zeit = kalender.zeitpunkt(welt.tick, welt.ticks_pro_tag)
    if welt.tick % welt.ticks_pro_tag != 0 or zeit.tag_in_jahreszeit != 1:
        return
    if zeit.tag_im_jahr == 1 and welt.tick > 0:
        welt.melde("neues_jahr", f"Das Jahr {zeit.jahr} beginnt.", jahr=zeit.jahr)
    welt.melde("jahreszeit", f"Der {zeit.jahreszeit} beginnt.", jahreszeit=zeit.jahreszeit)


def system_geburtstage(welt: Welt, zufall: random.Random) -> None:
    pro_jahr = kalender.ticks_pro_lebensjahr(welt.ticks_pro_tag, welt.lebensjahre)
    for b in welt.bewohner.values():
        if b.lebendig and welt.tick > b.geburtstick and (welt.tick - b.geburtstick) % pro_jahr == 0:
            alter = kalender.alter(welt, b.geburtstick)
            welt.melde("geburtstag", f"{b.name} wird {alter} Jahre alt.", (b.id,), alter=alter)


STANDARD_SYSTEME: tuple[System, ...] = (
    system_messwerte,  # zuerst: Zustand zu Tagesbeginn festhalten (liest nur)
    system_lage,  # Dürre usw. enden von selbst
    system_kalender,
    system_geburtstage,
    system_verblassen,  # Meinungen rücken langsam zur Mitte
    system_kinder,  # Schwangerschaften beginnen und enden (Phase 8.3)
    system_wirtschaftsjahr,  # Felder wachsen/verderben, Feuer verbraucht Holz
    system_handeln,  # erst entscheiden und handeln (schlafen, essen, trinken) …
    system_bauten,  # Besitzer bemerken Einbrüche
    system_verfall,  # leere Baustellen verfallen nach 20 Tagen
    system_entdecken,  # wer umherstreift, findet manchmal etwas
    dorfleben.begegnungen,
    system_schenken,  # Geschenke übergeben, wenn man sich trifft
    system_aufbewahren,  # Privatbesitz über der Grenze kommt ins Lager
    system_beduerfnisse,  # … dann verändern sich die Bedürfnisse
    system_gesundheit,  # Krankheit, Alter, Tod
    system_anblick,  # zuletzt: wer wach ist, merkt sich, wie es anderen in der Nähe geht
    system_miteinander,  # … und mit wem er gearbeitet, gebaut, gegessen oder gelernt hat
    system_tagesgeschehen,  # wen man wobei sieht, wie es um ein Treffen steht
    system_charakter,  # Taten zählen; Charakter und Berufe ändern sich langsam
    system_lagerbuch,  # Bestand zur Planstunde; wer am Lager ist, liest im Buch
)


def systeme_mit_ki(denken) -> tuple[System, ...]:
    """Standardsysteme plus Denken (vor dem Handeln, damit Pläne um 7 Uhr schon gelten)."""
    i = STANDARD_SYSTEME.index(system_handeln)
    return (*STANDARD_SYSTEME[:i], denken.system, *STANDARD_SYSTEME[i:])


# --- Schleife ------------------------------------------------------------------------------


class Simulation:
    def __init__(self, welt: Welt, systeme: Sequence[System] = STANDARD_SYSTEME) -> None:
        self.welt = welt
        self.systeme = tuple(systeme)

    def tick(self) -> None:
        """Einen Tick ausführen: alle Systeme der Reihe nach, dann die Uhr weiterstellen."""
        zufall = zufall_fuer_tick(self.welt)
        for system in self.systeme:
            system(self.welt, zufall)
        self.welt.tick += 1

    def laufen(
        self,
        ticks: int,
        speicherpfad: Path | str | None = None,
        anhalten: Callable[[], bool] | None = None,
    ) -> int:
        """`ticks` Ticks ausführen und die Zahl der ausgeführten Ticks zurückgeben.

        Mit Speicherpfad wird nach jedem Simulationstag und am Ende gesichert. `anhalten` wird
        zwischen zwei Ticks gefragt – so endet ein Abbruch nie mitten in einem Tick.
        """
        from eden.speicher import Weltspeicher  # spät importiert: Kern bleibt ohne Speicher nutzbar

        speicher = Weltspeicher(speicherpfad) if speicherpfad is not None else None
        ausgefuehrt = 0
        try:
            for _ in range(ticks):
                if anhalten is not None and anhalten():
                    break
                self.tick()
                ausgefuehrt += 1
                if speicher is not None and self.welt.tick % self.welt.ticks_pro_tag == 0:
                    speicher.speichern(self.welt)
            if speicher is not None:
                speicher.speichern(self.welt)
        finally:
            if speicher is not None:
                speicher.schliessen()
        return ausgefuehrt
