"""Wegfindung über Entfernungskarten.

Für jedes Ziel wird einmal berechnet, wie viele Schritte jedes Feld davon entfernt ist
(Breitensuche, 8 Nachbarn). Ein Bewohner geht dann immer auf das Nachbarfeld mit dem
kleinsten Wert – so findet jeder den Weg über die Brücke, ohne eigene Suche pro Bewohner.
Die Karten werden zwischengespeichert, solange sich das Gelände nicht ändert.
"""

from __future__ import annotations

import math
from collections import deque
from functools import lru_cache

from eden.simulation.karte import NICHT_BEGEHBAR

UNERREICHBAR = 1_000_000
NACHBARN = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))


def _begehbar(karte: tuple[str, ...], x: int, y: int) -> bool:
    return 0 <= y < len(karte) and 0 <= x < len(karte[0]) and karte[y][x] not in NICHT_BEGEHBAR


def _schritt_erlaubt(karte: tuple[str, ...], x: int, y: int, dx: int, dy: int) -> bool:
    """Diagonal nur, wenn man dabei keine Wasserecke schneidet."""
    if not _begehbar(karte, x + dx, y + dy):
        return False
    if dx and dy:
        return _begehbar(karte, x + dx, y) and _begehbar(karte, x, y + dy)
    return True


@lru_cache(maxsize=128)
def entfernungskarte(karte: tuple[str, ...], ziel: tuple[int, int]) -> tuple[tuple[int, ...], ...]:
    hoehe, breite = len(karte), len(karte[0])
    abstand = [[UNERREICHBAR] * breite for _ in range(hoehe)]
    zx, zy = ziel
    abstand[zy][zx] = 0
    offen = deque([ziel])
    while offen:
        x, y = offen.popleft()
        for dx, dy in NACHBARN:
            nx, ny = x + dx, y + dy
            if _schritt_erlaubt(karte, x, y, dx, dy) and abstand[ny][nx] == UNERREICHBAR:
                abstand[ny][nx] = abstand[y][x] + 1
                offen.append((nx, ny))
    return tuple(tuple(zeile) for zeile in abstand)


def schritte_bis(karte: list[str], von: tuple[float, float], ziel: tuple[int, int]) -> int:
    felder = entfernungskarte(tuple(karte), ziel)
    return felder[math.floor(von[1])][math.floor(von[0])]


def gehe(karte: list[str], x: float, y: float, ziel: tuple[int, int], schritte: int) -> tuple[float, float, bool]:
    """Bis zu `schritte` Felder Richtung Ziel gehen. Liefert neue Position und ob angekommen."""
    k = tuple(karte)
    felder = entfernungskarte(k, ziel)
    fx, fy = math.floor(x), math.floor(y)
    for _ in range(schritte):
        if felder[fy][fx] == 0:
            break
        bester = None
        for dx, dy in NACHBARN:
            if _schritt_erlaubt(k, fx, fy, dx, dy):
                wert = felder[fy + dy][fx + dx]
                if bester is None or wert < bester[0]:
                    bester = (wert, fx + dx, fy + dy)
        if bester is None or bester[0] >= felder[fy][fx]:
            break  # kein Weg (sollte bei zusammenhängender Karte nicht vorkommen)
        _, fx, fy = bester
        x, y = fx + 0.5, fy + 0.5
    return x, y, felder[fy][fx] == 0
