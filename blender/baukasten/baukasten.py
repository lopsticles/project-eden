"""Gebäude-Baukasten für Phase 7: Bauteile im Raster der Karte (1 Feld = 2,5 m).

Godot (godot/gemeinsam/gebaeude.gd) setzt daraus jedes Gebäude selbst zusammen – aus Art,
Grundfläche in Feldern, Türseite und Baufortschritt. Darum gibt es hier keine fertigen Häuser,
sondern nur Teile:

  wand, wand_fenster, wand_tuer, wand_tor        ein Feld breit, Fachwerk mit Putz
  wand_r, wand_fenster_r, wand_tuer_r, wand_tor_r dieselben als Rohbau (nur Holz, ohne Putz)
  pfosten                                          Eckpfosten
  sockel, sockel_ecke, sockel_kern                Bruchsteinsockel: ein Feld lang, Ecke, Mörtelkern
                                                   (Würfel 1 m, Godot skaliert ihn auf die Grundfläche)
  giebel_T, dach_LxT                               je Grundfläche: L = 1–4 Felder lang, T = 1–3 tief
  schornstein_T                                    passend zur Firsthöhe bei Tiefe T
  balken_stapel, stein_haufen                      Baumaterial auf der Baustelle

Maße und Formen kommen aus dem Stiltest (blender/stiltest/stiltest_huette.py), nur ist ein
Wandteil hier W = 2,5 m statt 2,0 m breit. Lage der Teile wie dort: Wand entlang x, Außenseite
bei y = 0, Dicke nach +y; Dach/Giebel/Sockel mit Nullpunkt an der Ecke vorne links.

Ausführen (Blender 4.5+):
  blender --background --python blender/baukasten/baukasten.py
Ergebnis: godot/modelle/baukasten/baukasten.glb (+ Strohtextur) und blender/baukasten/baukasten.blend
"""

import math
import random
import sys
from pathlib import Path

import bpy

REPO = Path(__file__).resolve().parents[2] if "__file__" in globals() else Path(r"D:\Projekte\Eden")
sys.path.insert(0, str(REPO / "blender" / "stiltest"))
import stiltest_huette as st  # Bauteile und Materialien des Stiltests

AUSGABE = REPO / "godot" / "modelle" / "baukasten"
FELD = 2.5
st.W = FELD  # die Funktionen des Stiltests lesen W, FIRST … erst beim Aufruf
W, H, T, P, B = st.W, st.H, st.T, st.P, st.B
LAENGEN = (1, 2, 3, 4)
TIEFEN = (1, 2, 3)

random.seed(4711)


def aussen(felder):
    """Außenmaß einer Seite mit `felder` Wandteilen und zwei Eckpfosten (wie in Godot)."""
    return felder * W + 2 * P


def first(tiefe_felder):
    return aussen(tiefe_felder) / 2 * math.tan(st.NEIGUNG)


# --- Wände (mittig im 2,5-m-Teil; Formen wie im Stiltest) --------------------------------------
def _ohne_putz(funktion):
    """Rohbau: dieselbe Wand, aber Putz, Glas und Blumen weglassen."""
    def rohbau(t, *a, **k):
        return None

    alt = (st._putz_mit_loch, st._sprossenfenster, st._blumenkasten)
    st._putz_mit_loch = st._sprossenfenster = st._blumenkasten = rohbau
    try:
        return funktion()
    finally:
        st._putz_mit_loch, st._sprossenfenster, st._blumenkasten = alt


def wand(c, name):
    ob = st.wand(c)
    ob.name = ob.data.name = name
    return ob


def wand_fenster(c, name):
    t = st.Teil(name)
    m = W / 2
    x0, x1, z0, z1 = m - 0.45, m + 0.45, 1.0, 2.05
    st._putz_mit_loch(t, (x0, x1, z0, z1))
    st._rahmen(t)
    t.quader((x0 - B, 0, 0), (x0, T, H), "holz_dunkel")
    t.quader((x1, 0, 0), (x1 + B, T, H), "holz_dunkel")
    t.quader((x0, 0, z1), (x1, T, z1 + B), "holz_dunkel")
    t.quader((x0 - B, -0.04, z0 - B), (x1 + B, T, z0), "holz_dunkel")
    t.balken((B / 2, 0.25), (x0 - B, 0.85), 0.11, T, "holz_dunkel")
    t.balken((W - B / 2, 0.25), (x1 + B, 0.85), 0.11, T, "holz_dunkel")
    t.balken((B / 2, H - 0.25), (x0 - B, z1 + B + 0.05), 0.11, T, "holz_dunkel")
    t.balken((W - B / 2, H - 0.25), (x1 + B, z1 + B + 0.05), 0.11, T, "holz_dunkel")
    st._sprossenfenster(t, x0, x1, z0, z1)
    st._blumenkasten(t, x0 - 0.05, x1 + 0.05, z0 - B)
    return t.fertig(c)


def _tuerbretter(t, x0, x1, z1, n):
    breite = (x1 - x0) / n
    for i in range(n):
        tiefe = 0.06 + random.uniform(-0.005, 0.005)
        t.quader((x0 + i * breite + 0.006, tiefe, 0.2), (x0 + (i + 1) * breite - 0.006, tiefe + 0.06, z1),
                 "holz_tuer")


def wand_tuer(c, name):
    t = st.Teil(name)
    m = W / 2
    x0, x1, z1 = m - 0.5, m + 0.5, 2.15
    st._putz_mit_loch(t, (x0, x1, 0.0, z1))
    st._rahmen(t)
    t.quader((x0 - B, 0, 0), (x0, T, H), "holz_dunkel")
    t.quader((x1, 0, 0), (x1 + B, T, H), "holz_dunkel")
    t.quader((x0 - B, 0, z1), (x1 + B, T, z1 + 0.16), "holz_dunkel")
    t.balken((B / 2, 0.25), (x0 - B, 1.2), 0.11, T, "holz_dunkel")
    t.balken((W - B / 2, 0.25), (x1 + B, 1.2), 0.11, T, "holz_dunkel")
    _tuerbretter(t, x0, x1, z1, 5)
    for z in (0.55, 1.75):
        t.quader((x0 + 0.04, 0.045, z), (x1 - 0.25, 0.062, z + 0.07), "eisen")
    t.quader_m((x1 - 0.17, 0.04, 1.1), (0.05, 0.04, 0.12), "eisen")
    t.quader((x0 - 0.15, -0.55, -st.SOCKEL), (x1 + 0.15, 0.0, -st.SOCKEL + 0.22), "stein_3")
    return t.fertig(c)


def wand_tor(c, name):
    """Breites Scheunentor (fast das ganze Feld), mit Andreaskreuz in den Torflügeln."""
    t = st.Teil(name)
    x0, x1, z1 = 0.3, W - 0.3, 2.3
    st._putz_mit_loch(t, (x0, x1, 0.0, z1))
    st._rahmen(t)
    t.quader((x0 - B, 0, 0), (x0, T, H), "holz_dunkel")
    t.quader((x1, 0, 0), (x1 + B, T, H), "holz_dunkel")
    t.quader((x0 - B, 0, z1), (x1 + B, T, z1 + 0.18), "holz_dunkel")
    _tuerbretter(t, x0, x1, z1, 10)
    m = W / 2
    for a, b in (((x0 + 0.1, 0.3), (m - 0.05, z1 - 0.1)), ((m - 0.05, 0.3), (x0 + 0.1, z1 - 0.1)),
                 ((m + 0.05, 0.3), (x1 - 0.1, z1 - 0.1)), ((x1 - 0.1, 0.3), (m + 0.05, z1 - 0.1))):
        t.balken(a, b, 0.09, 0.05, "holz_dunkel", y0=0.0)
    t.quader((m - 0.02, -0.01, 0.2), (m + 0.02, 0.06, z1), "holz_dunkel")  # Fuge zwischen den Flügeln
    t.quader((x0 - 0.1, -0.7, -st.SOCKEL), (x1 + 0.1, 0.0, -st.SOCKEL + 0.18), "stein_2")  # Rampe
    return t.fertig(c)


# --- Sockel (modular, sonst wäre jede Grundfläche ein eigener Steinhaufen) --------------------------
RAND = 0.06
STEINE = ["stein_1", "stein_2", "stein_3"]


def _steinreihe(t, x0, x1, y0, y1):
    for z0, z1 in ((0.0, 0.2), (0.2, st.SOCKEL)):
        p = x0 + random.uniform(-0.2, 0.0)
        while p < x1:
            b = random.uniform(0.3, 0.6)
            a, e = max(p, x0), min(p + b, x1)
            if e - a > 0.08:
                t.quader((a + 0.01, y0, z0 + 0.008), (e - 0.01, y1, z1 - 0.008), random.choice(STEINE))
            p += b


def sockel(c):
    """Ein Feld Sockel unter einer Wand: x 0..W, Außenseite y = 0 (Steine stehen RAND vor)."""
    t = st.Teil("sockel")
    _steinreihe(t, 0.0, W, -RAND, 0.32)
    return t.fertig(c, fase=0.035, segmente=1)


def sockel_ecke(c):
    """Unter einem Eckpfosten: x, y 0..P, ragt außen RAND vor."""
    t = st.Teil("sockel_ecke")
    for z0, z1 in ((0.0, 0.2), (0.2, st.SOCKEL)):
        t.quader((-RAND, -RAND, z0 + 0.008), (P + 0.02, P + 0.02, z1 - 0.008), random.choice(STEINE))
    return t.fertig(c, fase=0.035, segmente=1)


def sockel_kern(c):
    t = st.Teil("sockel_kern")
    t.quader((0, 0, 0), (1, 1, 1), "moertel")
    return t.fertig(c, fase=0)


# --- Material auf der Baustelle --------------------------------------------------------------------
def balken_stapel(c):
    t = st.Teil("balken_stapel")
    for lage in range(3):
        for i in range(4 - lage):
            y = (i + lage * 0.5) * 0.26
            t.quader_m((0, y, 0.12 + lage * 0.22), (2.2 + random.uniform(-0.2, 0.2), 0.22, 0.22),
                       random.choice(["holz_tuer", "holz_dunkel"]))
    return t.fertig(c, fase=0.03, segmente=2)


def stein_haufen(c):
    t = st.Teil("stein_haufen")
    for _ in range(26):
        r = random.uniform(0, 0.7)
        w = random.uniform(0, 2 * math.pi)
        g = random.uniform(0.22, 0.38)
        z = (0.75 - r) * 0.6 + g / 2
        t.quader_m((math.cos(w) * r, math.sin(w) * r, z), (g * 1.2, g, g * 0.8),
                   random.choice(["stein_1", "stein_2", "stein_3"]))
    return t.fertig(c, fase=0.05, segmente=2)


# --- Zusammenstellen und Export --------------------------------------------------------------------
def umbenennen(ob, name):
    ob.name = name
    ob.data.name = name
    return ob


def bauen():
    szene = bpy.data.scenes.get("Baukasten") or bpy.data.scenes.new("Baukasten")
    if bpy.context.window:
        bpy.context.window.scene = szene
    for me in [m for m in bpy.data.meshes if m.users == 0]:
        bpy.data.meshes.remove(me)
    c = st.sammlung_neu(szene, "Baukasten")
    teile = []
    for roh in (False, True):
        endung = "_r" if roh else ""

        def mach(f, name, endung=endung, roh=roh):
            return umbenennen(_ohne_putz(lambda: f(c, name + endung)) if roh else f(c, name + endung),
                              name + endung)

        teile += [mach(wand, "wand"), mach(wand_fenster, "wand_fenster"), mach(wand_tuer, "wand_tuer"),
                  mach(wand_tor, "wand_tor")]
    teile.append(umbenennen(st.eckpfosten(c), "pfosten"))
    teile += [sockel(c), sockel_ecke(c), sockel_kern(c)]
    for tiefe in TIEFEN:
        st.FIRST = first(tiefe)
        teile.append(umbenennen(st.giebel(c, aussen(tiefe)), f"giebel_{tiefe}"))
        schornstein = umbenennen(st.schornstein(c, st.SOCKEL + H + st.FIRST + 0.6), f"schornstein_{tiefe}")
        schornstein.modifiers["Fase"].segments = 1
        teile.append(schornstein)
        for laenge in LAENGEN:
            teile.append(umbenennen(st.strohdach(c, aussen(laenge), aussen(tiefe)), f"dach_{laenge}x{tiefe}"))
    teile += [balken_stapel(c), stein_haufen(c)]
    # nebeneinander aufreihen (nur zum Ansehen in Blender; Godot nimmt jedes Mesh am Nullpunkt)
    x = 0.0
    for ob in teile:
        ob.location = (x, 0, 0)
        x += ob.dimensions.x + 1.5
    return szene, c


def exportieren(szene, sammlung):
    st.AUSGABE = AUSGABE
    st.exportieren(szene, sammlung, "baukasten.glb")


if __name__ == "__main__":
    szene, kasten = bauen()
    exportieren(szene, kasten)
    if bpy.app.background:
        bpy.ops.wm.save_as_mainfile(filepath=str(REPO / "blender" / "baukasten" / "baukasten.blend"))
