"""Kalender: rechnet Ticks in Stunde, Tag, Jahreszeit und Jahr um.

Ein Jahr hat vier Jahreszeiten zu je 90 Tagen. Jahr 1 beginnt bei Tick 0 am ersten
Frühlingstag um Mitternacht.

Lebenszeit (Phase 8.1): In ein Simulationsjahr passen `Welt.lebensjahre` Lebensjahre – alle altern
gleich schneller, Jahreszeiten und Ernte bleiben, wie sie sind.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

JAHRESZEITEN = ("Frühling", "Sommer", "Herbst", "Winter")
TAGE_PRO_JAHRESZEIT = 90
TAGE_PRO_JAHR = TAGE_PRO_JAHRESZEIT * len(JAHRESZEITEN)


@dataclass(frozen=True)
class Zeitpunkt:
    jahr: int  # ab 1
    tag_im_jahr: int  # 1 bis TAGE_PRO_JAHR
    jahreszeit: str
    tag_in_jahreszeit: int  # 1 bis TAGE_PRO_JAHRESZEIT
    stunde: int  # 0 bis 23
    minute: int

    def __str__(self) -> str:
        return (f"Tag {self.tag_im_jahr} · {self.jahreszeit} · Jahr {self.jahr} · "
                f"{self.stunde:02d}:{self.minute:02d}")


def zeitpunkt(tick: int, ticks_pro_tag: int) -> Zeitpunkt:
    tag_absolut, tick_im_tag = divmod(tick, ticks_pro_tag)
    jahr_index, tag_index = divmod(tag_absolut, TAGE_PRO_JAHR)
    zeit_index, tag_in_zeit = divmod(tag_index, TAGE_PRO_JAHRESZEIT)
    minuten = tick_im_tag * 24 * 60 // ticks_pro_tag
    return Zeitpunkt(
        jahr=jahr_index + 1,
        tag_im_jahr=tag_index + 1,
        jahreszeit=JAHRESZEITEN[zeit_index],
        tag_in_jahreszeit=tag_in_zeit + 1,
        stunde=minuten // 60,
        minute=minuten % 60,
    )


def ticks_pro_jahr(ticks_pro_tag: int) -> int:
    return ticks_pro_tag * TAGE_PRO_JAHR


def ticks_pro_lebensjahr(ticks_pro_tag: int, lebensjahre: int = 1) -> int:
    """So viele Ticks dauert ein Lebensjahr, wenn `lebensjahre` in ein Simulationsjahr passen (Phase 8.1)."""
    return ticks_pro_jahr(ticks_pro_tag) // lebensjahre


def lebensjahre_pruefen(wert: object, ticks_pro_tag: int) -> int:
    """`[welt] lebensjahre_pro_jahr` – ganze Zahl, die ein Simulationsjahr in gleich lange Lebensjahre teilt."""
    try:
        zahl = int(wert)  # type: ignore[call-overload]
    except (TypeError, ValueError):
        zahl = 0
    if zahl < 1 or ticks_pro_jahr(ticks_pro_tag) % zahl or TAGE_PRO_JAHR % zahl:
        raise ValueError(f"lebensjahre_pro_jahr muss {TAGE_PRO_JAHR} Tage glatt teilen (1, 2, 3, 4, 5, 6, 8, …), "
                         f"nicht {wert!r}")
    return zahl


def alter_in_jahren(geburtstick: int, tick: int, ticks_pro_tag: int, lebensjahre: int = 1) -> int:
    return (tick - geburtstick) // ticks_pro_lebensjahr(ticks_pro_tag, lebensjahre)


def alter(welt: Any, geburtstick: int, tick: int | None = None) -> int:
    """Alter in Lebensjahren in dieser Welt (zu `tick`, sonst jetzt)."""
    return alter_in_jahren(geburtstick, welt.tick if tick is None else tick, welt.ticks_pro_tag,
                           getattr(welt, "lebensjahre", 1))
