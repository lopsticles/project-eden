"""Gelände und Orte der Welt, erzeugt aus dem Startwert.

Die Karte ist ein Raster aus Feldern; jedes Feld ist ein Zeichen. Gespeichert wird sie als
Liste von Zeilen (eine Zeichenkette pro Zeile) – kompakt und direkt als Text anzeigbar.
Koordinaten: x nach rechts, y nach unten; ein Bewohner bei (12.4, 30.9) steht auf Feld (12, 30).
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

# Geländearten
WIESE = "."
WALD = "T"
FLUSS = "~"
BRUECKE = "="
WEG = ":"
FELD = '"'
FELS = "^"
PLATZ = "#"

GELAENDE_NAMEN = {
    WIESE: "Wiese", WALD: "Wald", FLUSS: "Fluss", BRUECKE: "Brücke", WEG: "Weg",
    FELD: "Feld", FELS: "Fels", PLATZ: "Dorfplatz",
}
NICHT_BEGEHBAR = frozenset({FLUSS})

PLATZ_RADIUS = 3
WALD_SCHUTZABSTAND = 11  # rund ums Dorf wächst kein Wald


@dataclass
class Ort:
    """Ein benannter Ort mit Aufgabe, z. B. Brunnen oder Lager."""

    id: int
    art: str  # Grundorte, "ostufer" oder eine Gebäudeart
    name: str
    x: int
    y: int
    vorrat: dict[str, float] = field(default_factory=dict)  # z. B. {"nahrung": 400}
    bau: dict = field(default_factory=dict)  # nur bei Gebäuden (Phase 7), siehe bauen.py


def ist_begehbar(karte: list[str], x: float, y: float) -> bool:
    fx, fy = math.floor(x), math.floor(y)
    if not (0 <= fy < len(karte) and 0 <= fx < len(karte[0])):
        return False
    return karte[fy][fx] not in NICHT_BEGEHBAR


def gelaende(karte: list[str], x: float, y: float) -> str:
    return karte[math.floor(y)][math.floor(x)]


def _rauschen(zufall: random.Random, breite: int, hoehe: int, raster: int) -> list[list[float]]:
    """Weiches Zufallsrauschen (0..1): grobes Zufallsgitter, bilinear interpoliert."""
    gx, gy = breite // raster + 2, hoehe // raster + 2
    gitter = [[zufall.random() for _ in range(gx)] for _ in range(gy)]
    werte = []
    for y in range(hoehe):
        zeile = []
        for x in range(breite):
            ix, fx = divmod(x / raster, 1)
            iy, fy = divmod(y / raster, 1)
            ix, iy = int(ix), int(iy)
            oben = gitter[iy][ix] * (1 - fx) + gitter[iy][ix + 1] * fx
            unten = gitter[iy + 1][ix] * (1 - fx) + gitter[iy + 1][ix + 1] * fx
            zeile.append(oben * (1 - fy) + unten * fy)
        werte.append(zeile)
    return werte


def erzeuge_karte(startwert: int, breite: int, hoehe: int, *,
                  klassisch: bool = False) -> tuple[list[str], dict[int, Ort], tuple[int, int]]:
    """Karte, Orte und Dorfmitte erzeugen. Gleicher Startwert = gleiche Karte."""
    zufall = random.Random(f"karte:{startwert}")
    felder = [[WIESE] * breite for _ in range(hoehe)]
    mitte = (breite // 3 + zufall.randint(-2, 2), hoehe // 2 + zufall.randint(-3, 3))

    # Fluss: schlängelt sich von oben nach unten, rechts vom Dorf, zwei Felder breit.
    flussmitte = []
    # Platz für zwei Äcker im Westen und mindestens 22 Landspalten im Osten.
    fx = (breite * 2 // 3 if klassisch else mitte[0] + 15) + zufall.randint(-3, 3)
    for y in range(hoehe):
        fx += zufall.choice((-1, 0, 0, 0, 1))
        if klassisch:
            fx = min(max(fx, mitte[0] + 10), breite - 4)
        else:
            fx = min(max(fx, mitte[0] + 12), mitte[0] + 17, breite - 24)
        flussmitte.append(fx)
        felder[y][fx] = felder[y][fx + 1] = FLUSS

    # Wald und Fels aus weichem Rauschen, mit Abstand zum Dorf.
    wald = _rauschen(zufall, breite, hoehe, raster=9)
    fels = _rauschen(zufall, breite, hoehe, raster=12)
    for y in range(hoehe):
        for x in range(breite):
            if felder[y][x] != WIESE:
                continue
            abstand = math.dist((x, y), mitte)
            if abstand > WALD_SCHUTZABSTAND + 4 and fels[y][x] > 0.74:
                felder[y][x] = FELS
            elif abstand > WALD_SCHUTZABSTAND and wald[y][x] > 0.55:
                felder[y][x] = WALD

    # Dorfplatz rund um die Mitte.
    mx, my = mitte
    for y in range(my - PLATZ_RADIUS, my + PLATZ_RADIUS + 1):
        for x in range(mx - PLATZ_RADIUS, mx + PLATZ_RADIUS + 1):
            felder[y][x] = PLATZ

    # Weg vom Platz zum Fluss, dort eine Brücke; dahinter ein Stück Weg.
    for x in range(mx + PLATZ_RADIUS + 1, flussmitte[my]):
        felder[my][x] = WEG
    felder[my][flussmitte[my]] = felder[my][flussmitte[my] + 1] = BRUECKE
    for x in range(flussmitte[my] + 2, min(flussmitte[my] + 6, breite)):
        if felder[my][x] in (WIESE, WALD):
            felder[my][x] = WEG

    # Felder: Rechtecke zwischen Dorf und Fluss, oberhalb und unterhalb des Wegs.
    orte: dict[int, Ort] = {}

    def neuer_ort(art: str, name: str, x: int, y: int) -> None:
        nummer = len(orte) + 1
        orte[nummer] = Ort(nummer, art, name, x, y)

    links = mx + PLATZ_RADIUS + 2
    for nummer, (y0, y1) in enumerate(((my - 9, my - 3), (my + 3, my + 9)), start=1):
        rechts = min(flussmitte[y] for y in range(y0, y1)) - 2
        for y in range(y0, y1):
            for x in range(links, rechts):
                felder[y][x] = FELD
        neuer_ort("feld", f"Feld {nummer}", (links + rechts) // 2, (y0 + y1) // 2)

    neuer_ort("brunnen", "Brunnen", mx, my)
    neuer_ort("lager", "Lager", mx - 2, my - 2)
    neuer_ort("schlafplatz", "Lagerfeuer", mx + 2, my + 2)

    if not klassisch:
        ostufer, steinbruch = _ostufer(felder, mitte, flussmitte)
        # Holz bleibt am Westufer, selbst bei sehr dünnem Waldbestand.
        felder[my][mx - WALD_SCHUTZABSTAND - 1] = WALD

    for art, name, zeichen in (("holzplatz", "Holzplatz", WALD), ("steinbruch", "Steinbruch", FELS)):
        if not klassisch and art == "steinbruch":
            neuer_ort(art, name, *steinbruch)
            continue
        kandidaten = [(math.dist((x, y), mitte), x, y)
                      for y in range(hoehe) for x in range(breite)
                      if felder[y][x] == zeichen and (klassisch or x < flussmitte[y])]
        if kandidaten:
            _, x, y = min(kandidaten)
            neuer_ort(art, name, x, y)

    if not klassisch:
        neuer_ort("ostufer", "Ostufer", *ostufer)
    return ["".join(zeile) for zeile in felder], orte, mitte


def _ostufer(felder: list[list[str]], mitte: tuple[int, int],
             fluss: list[int]) -> tuple[tuple[int, int], tuple[int, int]]:
    """Zwei verbundene Uferwege, ein Treffpunkt mit Bauwiesen und ein Steinbruch."""
    mx, my = mitte
    nord = my - 12
    ost = mx + 22
    bruch = fluss[nord] + 5

    # Zusammenhängende Wiesen beiderseits des Ostwegs. Außerhalb bleibt das Ufer wild.
    for y in range(nord + 1, my + 14):
        rand = ost + 12 - (abs(y - my) // 4) ** 2
        for x in range(fluss[y] + 2, min(rand, len(felder[y]) - 1)):
            felder[y][x] = WIESE

    # Der nördliche Weg läuft am Rand der Felder entlang. Nur die beiden
    # Flusszellen der Querung werden zur Brücke.
    for y in range(nord, my + 1):
        felder[y][mx + PLATZ_RADIUS + 1] = WEG
    for x in range(mx + PLATZ_RADIUS + 1, ost + 1):
        felder[nord][x] = BRUECKE if fluss[nord] <= x < fluss[nord] + 2 else WEG
    for x in range(fluss[my] + 2, ost + 10):
        felder[my][x] = WEG
    for y in range(nord, my + 10):
        felder[y][ost] = WEG
    # Ein Rundweg fasst den südlichen Baugrund ein. Die Mitte bleibt frei.
    for i in range(1, 8):
        felder[my + i][ost + 9] = WEG
        felder[my + 9][ost + i] = WEG
    for dx, dy in ((7, 8), (8, 8), (8, 7)):
        felder[my + dy][ost + dx] = WEG
    for dx, dy in ((10, 0), (11, 0), (10, -1), (10, 1), (9, 8), (8, 9), (9, 9), (7, 10), (6, 10)):
        felder[my + dy][ost + dx] = WALD
    for y in range(my - 1, my + 2):
        for x in range(ost - 1, ost + 2):
            felder[y][x] = PLATZ

    for y in range(nord - 4, nord):
        for x in range(bruch - 2, bruch + 3):
            if x >= fluss[y] + 2 and math.dist((x, y), (bruch, nord - 2)) <= 2.3:
                felder[y][x] = FELS
    return (ost, my), (bruch, nord - 1)
