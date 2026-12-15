"""Stiltest: Fachwerkhütte mit Strohdach aus Bauteilen.

Erzeugt in Blender die Szene „Stiltest“ mit
  - Sammlung „Baukasten“: jedes Bauteil einmal (Ursprung = Bauteil-Nullpunkt),
  - Sammlung „Huette“:    die Hütte, zusammengesetzt aus verknüpften Kopien der Bauteile,
und exportiert beides als GLB nach godot/modelle/stiltest/.

Ausführen (Blender 4.5+):
  blender --background --python blender/stiltest/stiltest_huette.py
oder im Text-Editor von Blender „Run Script“.

Raster und Lage der Wandteile: Breite W entlang x, Dicke T entlang y (Außenseite bei y = 0),
Höhe entlang z. Alle Maße in Metern. Zielbild: docs/zielbild.png (warmes Abendlicht,
dickes gerundetes Strohdach, weißer Putz, dunkles Fachwerk, Bruchsteinsockel).
"""

import math
import random
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

# --- Maße ------------------------------------------------------------------------------------
W = 2.0  # Breite eines Wandteils
H = 2.6  # Wandhöhe
T = 0.2  # Wanddicke
P = 0.26  # Eckpfosten (quadratisch)
SOCKEL = 0.4  # Höhe des Steinsockels
NEIGUNG = math.radians(48)
STROH = 0.62  # Dicke der Strohdeckung
UEBERSTAND_TRAUFE = 0.95
UEBERSTAND_GIEBEL = 0.5
TEXTUR_M = 2.2  # Meter pro Wiederholung der Strohtextur

NX, NY = 3, 2  # Hütte: 3 Wandteile lang, 2 tief
LX = 2 * P + NX * W
LY = 2 * P + NY * W
FIRST = (LY / 2) * math.tan(NEIGUNG)  # Giebelhöhe über der Wandkrone

REPO = Path(__file__).resolve().parents[2] if "__file__" in globals() else Path(r"D:\Projekte\Eden")
AUSGABE = REPO / "godot" / "modelle" / "stiltest"

random.seed(4711)


# --- Materialien -----------------------------------------------------------------------------
def _lin(c):
    """sRGB (0..255) → linear."""
    out = []
    for v in c:
        v /= 255
        out.append(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)


FARBEN = {
    "putz": ((236, 224, 198), 0.9),
    "holz_dunkel": ((74, 46, 28), 0.8),
    "holz_tuer": ((112, 72, 40), 0.75),
    "stroh": ((214, 166, 82), 0.95),
    "stroh_hell": ((228, 186, 104), 0.95),
    "stroh_dunkel": ((160, 116, 54), 0.95),
    "stein_1": ((150, 138, 122), 0.9),
    "stein_2": ((128, 118, 104), 0.9),
    "stein_3": ((170, 158, 138), 0.9),
    "moertel": ((96, 88, 78), 1.0),
    "glas": ((58, 52, 44), 0.25),
    "eisen": ((40, 38, 36), 0.6),
    "blume_rot": ((206, 58, 52), 0.8),
    "blume_rosa": ((222, 118, 160), 0.8),
    "blume_lila": ((150, 98, 188), 0.8),
    "blatt": ((86, 124, 52), 0.85),
}


TEXTUREN = {"stroh": "textur_stroh", "stroh_hell": "textur_stroh"}


def strohtextur(name="textur_stroh", groesse=512):
    """Halme in Längsrichtung (v), golden mit hellen und dunklen Strähnen. Wird ins GLB gepackt."""
    import numpy as np

    img = bpy.data.images.get(name)
    if img:
        bpy.data.images.remove(img)
    rng = np.random.default_rng(4711)
    n = groesse
    # Je Spalte eine Halmhelligkeit (grob + fein), entlang v leicht wellig gezogen
    grob = np.repeat(rng.normal(0, 1, n // 16), 16)
    grob = np.convolve(np.tile(grob, 3), np.ones(41) / 41, "same")[n : 2 * n]
    fein = rng.normal(0, 1, n)
    spalte = 0.35 * grob + 0.65 * fein
    v = np.arange(n)
    versatz = (6 * np.sin(v[:, None] / n * 2 * np.pi * 3 + rng.uniform(0, 6, n)[None, :])).astype(int)
    idx = (np.arange(n)[None, :] + versatz) % n
    hell = spalte[idx]
    # kurze dunkle Halmenden, damit es nicht nach gebürstetem Metall aussieht
    enden = rng.random((n, n)) < 0.004
    for _ in range(3):
        enden |= np.roll(enden, 1, axis=0)
    hell = hell - enden * 1.6
    # einzelne helle Halme (Glanzlichter wie im Zielbild)
    hell = hell + (fein[idx] > 1.9) * 1.4
    hell = np.clip(hell * 0.065, -0.2, 0.15)
    # Bündel-Lagen: je Kachel 4 Reihen mit ausgefranster Kante; dunkler Schatten direkt unter
    # der Kante der Reihe darüber, helle Halmspitzen kurz vor der nächsten Kante
    kante = rng.integers(-10, 11, n)
    pos = ((v[:, None] + kante[None, :]) % (n // 4)) / (n // 4)
    hell = hell - 0.22 * np.exp(-pos * 14) + 0.06 * pos**4
    # großflächige Flecken (ältere/frischere Stellen)
    # Summe weniger schräger Wellen mit ganzzahliger Frequenz: weich und nahtlos kachelbar
    yy, xx = np.meshgrid(v, v, indexing="ij")
    flecken = np.zeros((n, n))
    for _ in range(6):
        fx, fy = rng.integers(1, 4, 2) * rng.choice([-1, 1], 2)
        flecken += np.sin(2 * np.pi * (fx * xx + fy * yy) / n + rng.uniform(0, 2 * np.pi))
    hell = np.clip(hell + 0.02 * flecken, -0.32, 0.2)
    basis = np.array([226, 186, 112]) / 255
    farbe = np.clip(basis[None, None, :] * (1 + hell[..., None] * np.array([1.0, 1.05, 1.2])), 0, 1)
    rgba = np.concatenate([farbe, np.ones((n, n, 1))], axis=2)
    img = bpy.data.images.new(name, n, n, alpha=False)
    img.pixels.foreach_set(rgba.astype(np.float32).ravel())
    img.pack()
    return img


def material(name):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
    farbe, rauheit = FARBEN[name]
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = _lin(farbe)
    bsdf.inputs["Roughness"].default_value = rauheit
    m.diffuse_color = _lin(farbe)
    textur = TEXTUREN.get(name)
    if textur and not any(n.type == "TEX_IMAGE" for n in nt.nodes):
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.get(textur) or strohtextur(textur)
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return m


def kasten_uv(bm, massstab=TEXTUR_M):
    """UVs per Planarprojektion je Fläche in Metern; auf Dachflächen läuft v die Schräge hinab."""
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        nrm = f.normal
        achsen = [Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))]
        t1 = min(achsen, key=lambda a: abs(a.dot(nrm)))
        t1 = (t1 - nrm * t1.dot(nrm)).normalized()
        t2 = nrm.cross(t1)
        for loop in f.loops:
            co = loop.vert.co
            loop[uv].uv = (co.dot(t1) / massstab, co.dot(t2) / massstab)


# --- Bauteil-Baukasten -----------------------------------------------------------------------
class Teil:
    """Sammelt Quader und Prismen zu einem Mesh mit mehreren Materialien."""

    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.mats = []

    def _mi(self, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        return self.mats.index(mat)

    def _faerben(self, verts, mat):
        idx = self._mi(mat)
        for f in {f for v in verts for f in v.link_faces}:
            f.material_index = idx

    def quader(self, mn, mx, mat, rot=None):
        mn, mx = Vector(mn), Vector(mx)
        mitte, groesse = (mn + mx) / 2, mx - mn
        return self.quader_m(mitte, groesse, mat, rot)

    def quader_m(self, mitte, groesse, mat, rot=None):
        verts = bmesh.ops.create_cube(self.bm, size=1.0)["verts"]
        m = Matrix.Translation(Vector(mitte))
        if rot is not None:
            m = m @ rot.to_4x4()
        m = m @ Matrix.Diagonal((*groesse, 1.0))
        bmesh.ops.transform(self.bm, matrix=m, verts=verts)
        self._faerben(verts, mat)
        return verts

    def balken(self, a, b, staerke, tiefe, mat, y0=0.0):
        """Balken in der x-z-Ebene von Punkt a nach b (je (x, z)), Tiefe entlang y."""
        a, b = Vector((a[0], 0, a[1])), Vector((b[0], 0, b[1]))
        d = b - a
        winkel = math.atan2(d.z, d.x)
        rot = Matrix.Rotation(-winkel, 3, "Y")
        mitte = (a + b) / 2 + Vector((0, y0 + tiefe / 2, 0))
        self.quader_m(mitte, (d.length, tiefe, staerke), mat, rot)

    def prisma_xz(self, punkte, y0, y1, mat):
        """Polygon in der x-z-Ebene, extrudiert von y0 nach y1."""
        vs = [self.bm.verts.new((x, y0, z)) for x, z in punkte]
        f = self.bm.faces.new(vs)
        ext = bmesh.ops.extrude_face_region(self.bm, geom=[f])
        neu = [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]
        bmesh.ops.translate(self.bm, vec=(0, y1 - y0, 0), verts=neu)
        bmesh.ops.recalc_face_normals(self.bm, faces=list(self.bm.faces))
        self._faerben(vs + neu, mat)

    def fertig(self, sammlung, fase=0.012, segmente=1):
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts, dist=1e-5)
        self.bm.normal_update()
        kasten_uv(self.bm)
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(material(m))
        ob = bpy.data.objects.new(self.name, me)
        sammlung.objects.link(ob)
        if fase:
            mod = ob.modifiers.new("Fase", "BEVEL")
            mod.width = fase
            mod.segments = segmente
            mod.limit_method = "ANGLE"
            mod.harden_normals = False
        return ob


# --- Fachwerk --------------------------------------------------------------------------------
B = 0.14  # Balkenstärke
VOR = 0.03  # Balken stehen vor dem Putz vor


def _putz_mit_loch(t, loch=None, z0=0.0, z1=H):
    """Putzfläche 0..W × z0..z1, optional mit rechteckigem Loch (x0, x1, lz0, lz1)."""
    y0, y1 = VOR, T - VOR
    if loch is None:
        t.quader((0, y0, z0), (W, y1, z1), "putz")
        return
    x0, x1, lz0, lz1 = loch
    t.quader((0, y0, z0), (x0, y1, z1), "putz")
    t.quader((x1, y0, z0), (W, y1, z1), "putz")
    if lz0 > z0:
        t.quader((x0, y0, z0), (x1, y1, lz0), "putz")
    if lz1 < z1:
        t.quader((x0, y0, lz1), (x1, y1, z1), "putz")


def _rahmen(t):
    """Schwelle, Rähm und halbe Pfosten an beiden Rändern (zwei Nachbarn = ein Pfosten)."""
    t.quader((0, 0, 0), (W, T, 0.2), "holz_dunkel")
    t.quader((0, 0, H - 0.18), (W, T, H), "holz_dunkel")
    t.quader((0, 0, 0), (B / 2, T, H), "holz_dunkel")
    t.quader((W - B / 2, 0, 0), (W, T, H), "holz_dunkel")


def wand(sammlung):
    t = Teil("wand")
    _putz_mit_loch(t)
    _rahmen(t)
    m = W / 2
    t.quader((m - B / 2, 0, 0), (m + B / 2, T, H), "holz_dunkel")  # Ständer
    t.quader((0, 0, 1.25), (W, T, 1.25 + B), "holz_dunkel")  # Riegel
    # Streben („Mann“-Figur): von unten außen zum Ständer
    t.balken((B / 2, 0.25), (m - B / 2, 1.2), 0.13, T, "holz_dunkel")
    t.balken((W - B / 2, 0.25), (m + B / 2, 1.2), 0.13, T, "holz_dunkel")
    t.balken((B / 2, H - 0.25), (m - B / 2, 1.45), 0.13, T, "holz_dunkel")
    t.balken((W - B / 2, H - 0.25), (m + B / 2, 1.45), 0.13, T, "holz_dunkel")
    return t.fertig(sammlung)


def _sprossenfenster(t, x0, x1, z0, z1, sprossen_x=2, sprossen_z=3):
    y = T / 2
    t.quader((x0, y - 0.01, z0), (x1, y + 0.01, z1), "glas")
    r = 0.05
    t.quader((x0, y - 0.04, z0), (x1, y + 0.04, z0 + r), "holz_dunkel")
    t.quader((x0, y - 0.04, z1 - r), (x1, y + 0.04, z1), "holz_dunkel")
    t.quader((x0, y - 0.04, z0), (x0 + r, y + 0.04, z1), "holz_dunkel")
    t.quader((x1 - r, y - 0.04, z0), (x1, y + 0.04, z1), "holz_dunkel")
    s = 0.025
    for i in range(1, sprossen_x):
        x = x0 + (x1 - x0) * i / sprossen_x
        t.quader((x - s, y - 0.03, z0), (x + s, y + 0.03, z1), "holz_dunkel")
    for i in range(1, sprossen_z):
        z = z0 + (z1 - z0) * i / sprossen_z
        t.quader((x0, y - 0.03, z - s), (x1, y + 0.03, z + s), "holz_dunkel")


def _blumenkasten(t, x0, x1, z):
    t.quader((x0, -0.24, z - 0.16), (x1, 0.0, z), "holz_tuer")
    farben = ["blume_rot", "blume_rosa", "blume_lila"]
    n = int((x1 - x0) / 0.09)
    for i in range(n):
        x = x0 + 0.06 + i * (x1 - x0 - 0.12) / max(n - 1, 1)
        yb = -0.12 + random.uniform(-0.05, 0.05)
        hoehe = random.uniform(0.08, 0.16)
        t.quader_m((x, yb, z + hoehe / 2), (0.1, 0.1, hoehe), "blatt")
        g = random.uniform(0.07, 0.1)
        t.quader_m(
            (x + random.uniform(-0.02, 0.02), yb, z + hoehe + g / 3),
            (g, g, g * 0.7),
            random.choice(farben),
        )


def wand_fenster(sammlung):
    t = Teil("wand_fenster")
    x0, x1, z0, z1 = 0.55, 1.45, 1.0, 2.05
    _putz_mit_loch(t, (x0, x1, z0, z1))
    _rahmen(t)
    t.quader((x0 - B, 0, 0), (x0, T, H), "holz_dunkel")
    t.quader((x1, 0, 0), (x1 + B, T, H), "holz_dunkel")
    t.quader((x0, 0, z1), (x1, T, z1 + B), "holz_dunkel")  # Sturz
    t.quader((x0 - B, -0.04, z0 - B), (x1 + B, T, z0), "holz_dunkel")  # Brüstungsriegel
    t.balken((B / 2, 0.25), (x0 - B, 0.85), 0.11, T, "holz_dunkel")
    t.balken((W - B / 2, 0.25), (x1 + B, 0.85), 0.11, T, "holz_dunkel")
    _sprossenfenster(t, x0, x1, z0, z1)
    _blumenkasten(t, x0 - 0.05, x1 + 0.05, z0 - B)
    return t.fertig(sammlung)


def wand_tuer(sammlung):
    t = Teil("wand_tuer")
    x0, x1, z1 = 0.5, 1.5, 2.15
    _putz_mit_loch(t, (x0, x1, 0.0, z1))
    _rahmen(t)
    t.quader((x0 - B, 0, 0), (x0, T, H), "holz_dunkel")
    t.quader((x1, 0, 0), (x1 + B, T, H), "holz_dunkel")
    t.quader((x0 - B, 0, z1), (x1 + B, T, z1 + 0.16), "holz_dunkel")  # Sturz
    # Bretter, leicht zurückgesetzt
    n = 5
    breite = (x1 - x0) / n
    for i in range(n):
        tiefe = 0.06 + random.uniform(-0.005, 0.005)
        t.quader(
            (x0 + i * breite + 0.006, tiefe, 0.2),
            (x0 + (i + 1) * breite - 0.006, tiefe + 0.06, z1),
            "holz_tuer",
        )
    for z in (0.55, 1.75):
        t.quader((x0 + 0.04, 0.045, z), (x1 - 0.25, 0.062, z + 0.07), "eisen")  # Bänder
    t.quader_m((x1 - 0.17, 0.04, 1.1), (0.05, 0.04, 0.12), "eisen")  # Griff
    # Trittstein vor der Tür (reicht bis auf den Boden: Sockelhöhe)
    t.quader((x0 - 0.15, -0.55, -SOCKEL), (x1 + 0.15, 0.0, -SOCKEL + 0.22), "stein_3")
    return t.fertig(sammlung)


def eckpfosten(sammlung):
    t = Teil("eckpfosten")
    t.quader((0, 0, 0), (P, P, H), "holz_dunkel")
    return t.fertig(sammlung)


def giebel(sammlung, breite):
    """Giebeldreieck über einer Wand der Länge `breite` (x), Höhe FIRST."""
    t = Teil(f"giebel_{breite:.1f}".replace(".", "_"))
    m = breite / 2
    t.prisma_xz([(0, 0), (breite, 0), (m, FIRST)], VOR, T - VOR, "putz")
    t.quader((0, 0, 0), (breite, T, 0.16), "holz_dunkel")  # Schwelle
    t.quader((m - B / 2, 0, 0), (m + B / 2, T, FIRST - 0.15), "holz_dunkel")  # Firstständer
    # Sparren: Außenkante auf der Dachlinie
    n = Vector((-math.sin(NEIGUNG), 0, math.cos(NEIGUNG)))
    for a, b, nn in (((0, 0), (m, FIRST), n), ((breite, 0), (m, FIRST), Vector((-n.x, 0, n.z)))):
        off = -nn * (B / 2)
        t.balken((a[0] + off.x, a[1] + off.z), (b[0] + off.x, b[1] + off.z), B, T, "holz_dunkel")
    # Kehlbalken und Streben
    zk = FIRST * 0.45
    xk = zk / math.tan(NEIGUNG)
    t.quader((xk, 0, zk), (breite - xk, T, zk + 0.12), "holz_dunkel")
    t.balken((0.5, 0.16), (m - B / 2, zk), 0.11, T, "holz_dunkel")
    t.balken((breite - 0.5, 0.16), (m + B / 2, zk), 0.11, T, "holz_dunkel")
    _sprossenfenster(t, m - 0.3, m + 0.3, zk + 0.35, zk + 0.95, 2, 2)
    return t.fertig(sammlung)


# --- Dach ------------------------------------------------------------------------------------
def strohdach(sammlung, laenge, tiefe):
    """Satteldach mit Firstlinie entlang x; Nullpunkt = Wandkrone vorne links (Außenkante)."""
    t = Teil("strohdach")
    a = NEIGUNG
    first = Vector((0, tiefe / 2, FIRST))
    schraege = (tiefe / 2) / math.cos(a)
    x0, x1 = -UEBERSTAND_GIEBEL, laenge + UEBERSTAND_GIEBEL
    for seite in (-1, 1):
        # s: vom First zur Traufe; n: Normale nach außen
        s = Vector((0, seite * math.cos(a), -math.sin(a)))
        n = Vector((0, seite * math.sin(a), math.cos(a)))
        y_achse = s if seite > 0 else -s
        rot = Matrix((Vector((1, 0, 0)), y_achse, n)).transposed()
        if rot.determinant() < 0:
            rot = Matrix((Vector((1, 0, 0)), -y_achse, n)).transposed()
        # Lagen von oben nach unten, jede etwas weiter außen (gestufte Deckung)
        lagen = 3
        gesamt = schraege + UEBERSTAND_TRAUFE
        stueck = gesamt / lagen
        for i in range(lagen):
            v0 = i * stueck - 0.1
            v1 = (i + 1) * stueck + 0.15
            dicke = STROH
            # obere Lage liegt außen auf der unteren auf (wie Dachdeckung von unten nach oben)
            breite = (x1 - x0) + 0.05 * (lagen - 1 - i)
            mitte = first + s * ((v0 + v1) / 2) + n * (dicke / 2 + 0.07 * (lagen - 1 - i))
            t.quader_m(mitte, (breite, v1 - v0, dicke), "stroh", rot)
    bmesh.ops.translate(t.bm, vec=((x0 + x1) / 2, 0, 0), verts=t.bm.verts)
    # First: dicke, gerundete Wulst aus dunklerem Stroh
    hoehe = STROH / math.cos(a)
    t.quader_m(
        ((x0 + x1) / 2, tiefe / 2, FIRST + hoehe - 0.12),
        (x1 - x0 + 0.2, 0.8, 0.8),
        "stroh_dunkel",
        Matrix.Rotation(math.radians(45), 3, "X"),
    )
    return t.fertig(sammlung, fase=0.24, segmente=4)


# --- Stein -----------------------------------------------------------------------------------
def schornstein(sammlung, hoehe):
    """Bruchstein-Schornstein, Nullpunkt = Mitte unten an der Wand-Außenseite (wächst nach -y)."""
    t = Teil("schornstein")
    steine = ["stein_1", "stein_2", "stein_3"]
    z = 0.0
    while z < hoehe:
        lage = random.uniform(0.2, 0.3)
        breite = 1.0 if z < 1.4 else 0.75  # unten breiter (Feuerstelle)
        tiefe = 0.75 if z < 1.4 else 0.6
        x = -breite / 2
        while x < breite / 2 - 0.05:
            b = min(random.uniform(0.25, 0.45), breite / 2 - x)
            jx, jy = random.uniform(-0.015, 0.015), random.uniform(-0.03, 0.0)
            t.quader(
                (x + 0.008 + jx, -tiefe + jy, z),
                (x + b - 0.008 + jx, 0.0, z + lage - 0.012),
                random.choice(steine),
            )
            x += b
        t.quader((-breite / 2 + 0.04, -tiefe + 0.04, z), (breite / 2 - 0.04, -0.02, z + lage), "moertel")
        z += lage
    # Abdeckung mit kleinem Aufsatz
    t.quader((-0.45, -0.68, z), (0.45, 0.08, z + 0.1), "stein_2")
    t.quader((-0.22, -0.45, z + 0.1), (0.22, -0.15, z + 0.4), "stein_1")
    t.quader((-0.3, -0.53, z + 0.4), (0.3, -0.07, z + 0.48), "stein_2")
    return t.fertig(sammlung, fase=0.03, segmente=2)


def sockel(sammlung, laenge, tiefe):
    """Bruchsteinsockel unter dem Grundriss, Nullpunkt = Ecke vorne links am Boden."""
    t = Teil("sockel")
    steine = ["stein_1", "stein_2", "stein_3"]
    rand = 0.06
    t.quader((0.1, 0.1, 0), (laenge - 0.1, tiefe - 0.1, SOCKEL - 0.02), "moertel")

    def reihe(laenge_r, setze):
        lagen = [(0.0, 0.2), (0.2, SOCKEL)]
        for z0, z1 in lagen:
            p = random.uniform(-0.2, 0.0)
            while p < laenge_r:
                b = random.uniform(0.3, 0.6)
                a, e = max(p, -rand), min(p + b, laenge_r + rand)
                if e - a > 0.08:
                    setze(a + 0.01, e - 0.01, z0 + 0.008, z1 - 0.008)
                p += b

    def vorne(a, e, z0, z1, y=0.0):
        t.quader((a, y - rand, z0), (e, y + 0.32, z1), random.choice(steine))

    def hinten(a, e, z0, z1):
        t.quader((a, tiefe - 0.32, z0), (e, tiefe + rand, z1), random.choice(steine))

    def links(a, e, z0, z1):
        t.quader((-rand, a, z0), (0.32, e, z1), random.choice(steine))

    def rechts(a, e, z0, z1):
        t.quader((laenge - 0.32, a, z0), (laenge + rand, e, z1), random.choice(steine))

    reihe(laenge, vorne)
    reihe(laenge, hinten)
    reihe(tiefe, links)
    reihe(tiefe, rechts)
    return t.fertig(sammlung, fase=0.035, segmente=2)


# --- Zusammenbau -----------------------------------------------------------------------------
def kopie(teil, sammlung, ort, drehung_grad=0.0):
    ob = bpy.data.objects.new(teil.name, teil.data)  # verknüpfte Kopie: gleiches Mesh
    for mod in teil.modifiers:
        neu = ob.modifiers.new(mod.name, mod.type)
        for attr in ("width", "segments", "limit_method", "harden_normals"):
            setattr(neu, attr, getattr(mod, attr))
    ob.location = ort
    ob.rotation_euler = (0, 0, math.radians(drehung_grad))
    sammlung.objects.link(ob)
    return ob


def sammlung_neu(szene, name):
    alt = bpy.data.collections.get(name)
    if alt:
        for ob in list(alt.objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.collections.remove(alt)
    c = bpy.data.collections.new(name)
    szene.collection.children.link(c)
    return c


def bauen():
    szene = bpy.data.scenes.get("Stiltest") or bpy.data.scenes.new("Stiltest")
    if bpy.context.window:  # im Hintergrundmodus gibt es kein Fenster
        bpy.context.window.scene = szene
    for me in [m for m in bpy.data.meshes if m.users == 0]:
        bpy.data.meshes.remove(me)

    kasten = sammlung_neu(szene, "Baukasten")
    huette = sammlung_neu(szene, "Huette")

    teile = {
        "wand": wand(kasten),
        "fenster": wand_fenster(kasten),
        "tuer": wand_tuer(kasten),
        "pfosten": eckpfosten(kasten),
        "giebel": giebel(kasten, LY),
        "dach": strohdach(kasten, LX, LY),
        "schornstein": schornstein(kasten, SOCKEL + H + FIRST + 0.6),
        "sockel": sockel(kasten, LX, LY),
    }
    # Baukasten nebeneinander hinter der Hütte aufreihen
    x = 0.0
    for ob in teile.values():
        ob.location = (x, LY + 16.0, 0)
        x += ob.dimensions.x + 1.0

    z = SOCKEL
    kopie(teile["sockel"], huette, (0, 0, 0))
    vorne = ["wand", "tuer", "fenster"]
    hinten = ["fenster", "wand", "fenster"]
    links = ["fenster", "wand"]
    rechts = ["wand", "fenster"]
    for i, name in enumerate(vorne):
        kopie(teile[name], huette, (P + i * W, 0, z), 0)
    for i, name in enumerate(hinten):
        kopie(teile[name], huette, (P + (i + 1) * W, LY, z), 180)
    for j, name in enumerate(links):
        kopie(teile[name], huette, (0, P + (j + 1) * W, z), -90)
    for j, name in enumerate(rechts):
        kopie(teile[name], huette, (LX, P + j * W, z), 90)
    for ort in ((0, 0), (LX - P, 0), (0, LY - P), (LX - P, LY - P)):
        kopie(teile["pfosten"], huette, (*ort, z), 0)
    kopie(teile["giebel"], huette, (0, LY, z + H), -90)
    kopie(teile["giebel"], huette, (LX, 0, z + H), 90)
    kopie(teile["dach"], huette, (0, 0, z + H), 0)
    # Schornstein außen am rechten Giebel, vor der glatten Wand (nicht vor Giebel- oder Wandfenster)
    kopie(teile["schornstein"], huette, (LX, P + W / 2, 0), 90)
    return szene, kasten, huette


def vorschau(szene):
    """Abendsonne, Wiese und Kamera wie im Zielbild – nur zum Ansehen, wird nicht exportiert."""
    c = sammlung_neu(szene, "Vorschau")
    sonne = bpy.data.lights.get("Abendsonne") or bpy.data.lights.new("Abendsonne", "SUN")
    sonne.energy = 4.0
    sonne.color = (1.0, 0.78, 0.55)
    sonne.angle = math.radians(3)
    ob = bpy.data.objects.new("Abendsonne", sonne)
    ob.rotation_euler = (math.radians(62), 0, math.radians(-125))
    c.objects.link(ob)
    me = bpy.data.meshes.get("Wiese")
    if me is None:
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=20)
        me = bpy.data.meshes.new("Wiese")
        bm.to_mesh(me)
        bm.free()
        gm = bpy.data.materials.new("wiese")
        gm.diffuse_color = _lin((104, 132, 56))
        gm.use_nodes = True
        bsdf = next(n for n in gm.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Base Color"].default_value = _lin((104, 132, 56))
        me.materials.append(gm)
    wiese = bpy.data.objects.new("Wiese", me)
    wiese.location = (LX / 2, LY / 2, 0)
    c.objects.link(wiese)
    kam = bpy.data.cameras.get("Blick") or bpy.data.cameras.new("Blick")
    kam.lens = 50
    k = bpy.data.objects.new("Blick", kam)
    k.location = (LX / 2 - 15.0, LY / 2 - 17.0, 13.5)
    richtung = Vector((LX / 2, LY / 2, 2.4)) - k.location
    k.rotation_euler = richtung.to_track_quat("-Z", "Y").to_euler()
    c.objects.link(k)
    szene.camera = k
    welt = szene.world or bpy.data.worlds.new("Abendhimmel")
    szene.world = welt
    welt.use_nodes = True
    bg = next(n for n in welt.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = _lin((236, 196, 150))
    bg.inputs["Strength"].default_value = 0.6
    szene.view_settings.view_transform = "AgX"


def exportieren(szene, sammlung, datei):
    """Exportiert genau eine Sammlung der Szene (unabhängig von Auswahl und offener Szene)."""
    AUSGABE.mkdir(parents=True, exist_ok=True)
    ebene = szene.view_layers[0]
    ebene.active_layer_collection = ebene.layer_collection.children[sammlung.name]
    with bpy.context.temp_override(scene=szene, view_layer=ebene):
        bpy.ops.export_scene.gltf(
            filepath=str(AUSGABE / datei),
            export_format="GLB",
            use_active_collection=True,
            use_active_scene=True,
            export_apply=True,
            export_yup=True,
        )
    print("exportiert:", AUSGABE / datei)


if __name__ == "__main__":
    szene, kasten, huette = bauen()
    vorschau(szene)
    exportieren(szene, huette, "huette.glb")
    exportieren(szene, kasten, "baukasten.glb")
    if bpy.app.background:  # beim Lauf von der Kommandozeile auch die .blend aktualisieren
        bpy.ops.wm.save_as_mainfile(filepath=str(REPO / "blender" / "stiltest" / "stiltest_huette.blend"))
