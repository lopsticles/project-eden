"""Eigene Bäume und Büsche im Stil des Zielbilds (docs/zielbild.png).

Runde, üppige Laubkronen aus mehreren unregelmäßigen Blattballen, Tannen aus gestapelten
Kegeln, Büsche. Die Blattfarbe hängt von Richtung und Höhe jeder Fläche ab: oben und zur
Sonne hell, unten und innen dunkel – wie die gemalte Licht-/Schattenwirkung im Zielbild.

Jede Variante wird als eigenes GLB nach godot/modelle/natur/ exportiert (Ursprung = Stammfuß,
Maße in Metern). Ausführen:
  blender --background --python blender/natur/baeume.py
"""

import math
import random
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

REPO = Path(__file__).resolve().parents[2] if "__file__" in globals() else Path(r"D:\Projekte\Eden")
AUSGABE = REPO / "godot" / "modelle" / "natur"


def _lin(c):
    out = []
    for v in c:
        v /= 255
        out.append(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)


FARBEN = {
    "rinde": ((96, 64, 40), 0.9),
    "rinde_dunkel": ((70, 46, 30), 0.9),
    "blatt_schatten": ((58, 84, 34), 0.9),
    "blatt_dunkel": ((82, 112, 40), 0.9),
    "blatt": ((112, 142, 50), 0.85),
    "blatt_hell": ((150, 170, 64), 0.85),
    "blatt_licht": ((186, 190, 84), 0.85),
    "nadel_schatten": ((38, 62, 38), 0.9),
    "nadel_dunkel": ((52, 82, 46), 0.9),
    "nadel": ((70, 104, 54), 0.9),
    "nadel_hell": ((98, 130, 64), 0.9),
    "laub": ((255, 255, 255), 0.85),  # Farbe kommt aus der Vertexfarbe „Farbe“
}
LAUB = ["blatt_schatten", "blatt_dunkel", "blatt", "blatt_hell", "blatt_licht"]
NADEL = ["nadel_schatten", "nadel_dunkel", "nadel", "nadel_hell", "nadel_hell"]
FEINHEIT = {"ballen": 3, "kegel": 16}  # Unterteilung der Blattballen, Segmente der Tannenkegel
SONNE = Vector((-0.5, 0.6, 0.8)).normalized()  # Lichtrichtung für die Farbwahl (Blender-Achsen)


def material(name):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    farbe, rauheit = FARBEN[name]
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = _lin(farbe)
    bsdf.inputs["Roughness"].default_value = rauheit
    m.diffuse_color = _lin(farbe)
    if name == "laub" and not any(n.type == "VERTEX_COLOR" for n in nt.nodes):
        vc = nt.nodes.new("ShaderNodeVertexColor")
        vc.layer_name = "Farbe"
        nt.links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])  # → COLOR_0 im GLB
    return m


def _verlauf(namen, t):
    """Lineare Farbe zwischen den Palettenstufen, t in 0..1."""
    t = min(max(t, 0.0), 1.0) * (len(namen) - 1)
    i = min(int(t), len(namen) - 2)
    a, b = _lin(FARBEN[namen[i]][0]), _lin(FARBEN[namen[i + 1]][0])
    f = t - i
    return tuple(a[k] * (1 - f) + b[k] * f for k in range(3)) + (1.0,)


class Gewaechs:
    def __init__(self, name, seed):
        self.name = name
        self.bm = bmesh.new()
        self.mats = []
        self.rng = random.Random(seed)
        self.laub = []  # Flächen, die später nach Licht eingefärbt werden

    def mi(self, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        return self.mats.index(mat)

    def ast(self, a, b, r0, r1, mat="rinde", segmente=7):
        """Kegelstumpf von Punkt a nach b."""
        a, b = Vector(a), Vector(b)
        d = b - a
        geo = bmesh.ops.create_cone(
            self.bm, cap_ends=True, segments=segmente, radius1=r0, radius2=r1, depth=d.length
        )
        rot = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()
        m = Matrix.Translation((a + b) / 2) @ rot
        bmesh.ops.transform(self.bm, matrix=m, verts=geo["verts"])
        idx = self.mi(mat)
        for f in {f for v in geo["verts"] for f in v.link_faces}:
            f.material_index = idx
            f.smooth = True

    def ballen(self, mitte, radius, quetschen=0.85, beulen=0.22, unterteilung=None):
        """Unregelmäßiger Blattballen (Ikosaeder, mit Rauschen ausgebeult, unten abgeflacht)."""
        geo = bmesh.ops.create_icosphere(self.bm, subdivisions=unterteilung or FEINHEIT["ballen"], radius=1.0)
        versatz = Vector((self.rng.uniform(0, 100), self.rng.uniform(0, 100), self.rng.uniform(0, 100)))
        for v in geo["verts"]:
            n = v.co.normalized()
            f = 1 + beulen * noise.noise(n * 1.8 + versatz) + 0.5 * beulen * noise.noise(n * 4 + versatz)
            co = n * radius * f
            if co.z < 0:
                co.z *= quetschen * 0.8
            else:
                co.z *= quetschen
            v.co = co + Vector(mitte)
        flaechen = list({f for v in geo["verts"] for f in v.link_faces})
        for f in flaechen:
            f.smooth = True
        self.laub.extend(flaechen)

    def kegel(self, z0, z1, r, segmente=None, beulen=0.12):
        segmente = segmente or FEINHEIT["kegel"]
        """Tannenstufe: Kegel mit gewelltem Rand und leicht gewölbter Unterseite."""
        geo = bmesh.ops.create_cone(
            self.bm, cap_ends=True, segments=segmente, radius1=r, radius2=0.0, depth=z1 - z0
        )
        versatz = self.rng.uniform(0, 100)
        for v in geo["verts"]:
            co = v.co.copy()
            if co.z < 0 and co.xy.length > 0.01:  # Rand: wellig, leicht hängend
                w = math.atan2(co.y, co.x)
                f = 1 + beulen * math.sin(w * 5 + versatz) + beulen * 0.5 * noise.noise(Vector((w, versatz, 0)))
                co.x *= f
                co.y *= f
                co.z -= 0.15 * r * (1 + math.sin(w * 3 + versatz))
            v.co = co + Vector((0, 0, (z0 + z1) / 2))
        flaechen = list({f for v in geo["verts"] for f in v.link_faces})
        for f in flaechen:
            f.smooth = True
        self.laub.extend(flaechen)

    def faerben(self, farben, z_unten, z_oben):
        """Weicher Farbverlauf je Ecke aus Licht (Normale · Sonne), Höhe und großem Rauschen."""
        self.bm.normal_update()
        idx = self.mi("laub")
        schicht = self.bm.loops.layers.float_color.get("Farbe") or self.bm.loops.layers.float_color.new("Farbe")
        versatz = Vector((self.rng.uniform(0, 50), self.rng.uniform(0, 50), 0))
        cache = {}
        for f in self.laub:
            f.material_index = idx
            for loop in f.loops:
                v = loop.vert
                if v not in cache:
                    licht = v.normal.dot(SONNE)  # −1..1
                    hoehe = (v.co.z - z_unten) / max(z_oben - z_unten, 0.1)
                    flecken = noise.noise(v.co * 0.9 + versatz)
                    wert = 0.42 * licht + 0.5 * (hoehe * 2 - 1) + 0.3 * flecken
                    cache[v] = _verlauf(farben, (wert + 1) / 2)
                loop[schicht] = cache[v]

    def fertig(self, sammlung):
        me = bpy.data.meshes.get(self.name)
        if me:
            bpy.data.meshes.remove(me)
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(material(m))
        ob = bpy.data.objects.new(self.name, me)
        sammlung.objects.link(ob)
        return ob


# --- Varianten -------------------------------------------------------------------------------
def laubbaum(name, seed, hoehe=7.0, krone=2.6, ballen_zahl=7):
    g = Gewaechs(name, seed)
    r = g.rng
    stamm_oben = hoehe - krone * 1.25
    neig = Vector((r.uniform(-0.25, 0.25), r.uniform(-0.25, 0.25), 0))
    spitze = Vector((0, 0, stamm_oben)) + neig
    g.ast((0, 0, -0.2), spitze, 0.32, 0.2)
    # Wurzelansätze
    for i in range(4):
        w = i * math.pi / 2 + r.uniform(-0.3, 0.3)
        g.ast((0, 0, 0.5), (math.cos(w) * 0.55, math.sin(w) * 0.55, -0.05), 0.16, 0.06, "rinde_dunkel", 5)
    mitte = spitze + Vector((0, 0, krone * 0.75))
    # Äste vom Stammende in die Krone
    for i in range(3):
        w = i * 2 * math.pi / 3 + r.uniform(-0.4, 0.4)
        ziel = mitte + Vector((math.cos(w) * krone * 0.55, math.sin(w) * krone * 0.55, -krone * 0.1))
        g.ast(spitze - Vector((0, 0, 0.3)), ziel, 0.16, 0.06)
    # Krone: großer Mittelballen, Ring von Ballen darum, kleine oben
    g.ballen(mitte, krone * 0.85)
    for i in range(ballen_zahl):
        w = i * 2 * math.pi / ballen_zahl + r.uniform(-0.25, 0.25)
        d = krone * r.uniform(0.6, 0.8)
        z = r.uniform(-0.35, 0.15) * krone
        g.ballen(mitte + Vector((math.cos(w) * d, math.sin(w) * d, z)), krone * r.uniform(0.45, 0.6))
    for i in range(3):
        w = r.uniform(0, 2 * math.pi)
        g.ballen(
            mitte + Vector((math.cos(w) * krone * 0.3, math.sin(w) * krone * 0.3, krone * r.uniform(0.45, 0.6))),
            krone * r.uniform(0.4, 0.5),
        )
    g.faerben(LAUB, mitte.z - krone * 1.1, mitte.z + krone * 1.1)
    return g


def tanne(name, seed, hoehe=9.0, breite=2.2, stufen=5):
    g = Gewaechs(name, seed)
    r = g.rng
    g.ast((0, 0, -0.2), (0, 0, hoehe * 0.35), 0.28, 0.2, "rinde_dunkel")
    unten = hoehe * 0.18
    for i in range(stufen):
        t = i / stufen
        z0 = unten + t * (hoehe - unten) * 0.85
        hoehe_stufe = (hoehe - unten) * (0.42 - 0.12 * t)
        g.kegel(z0, z0 + hoehe_stufe, breite * (1 - 0.72 * t) * r.uniform(0.95, 1.05))
    g.faerben(NADEL, unten, hoehe)
    return g


def busch(name, seed, groesse=1.1, ballen_zahl=4):
    g = Gewaechs(name, seed)
    r = g.rng
    g.ballen((0, 0, groesse * 0.45), groesse * 0.7, quetschen=0.8)
    for i in range(ballen_zahl):
        w = i * 2 * math.pi / ballen_zahl + r.uniform(-0.4, 0.4)
        d = groesse * r.uniform(0.45, 0.65)
        g.ballen((math.cos(w) * d, math.sin(w) * d, groesse * 0.3), groesse * r.uniform(0.4, 0.55), quetschen=0.8)
    g.faerben(LAUB, 0, groesse * 1.1)
    return g


VARIANTEN = [
    lambda: laubbaum("laubbaum_a", 1, hoehe=7.5, krone=2.7, ballen_zahl=7),
    lambda: laubbaum("laubbaum_b", 2, hoehe=6.5, krone=2.4, ballen_zahl=6),
    lambda: laubbaum("laubbaum_c", 3, hoehe=8.5, krone=3.0, ballen_zahl=8),
    lambda: laubbaum("laubbaum_klein", 4, hoehe=4.5, krone=1.6, ballen_zahl=5),
    lambda: tanne("tanne_a", 5, hoehe=10.0, breite=2.4),
    lambda: tanne("tanne_b", 6, hoehe=8.0, breite=2.0, stufen=4),
    lambda: busch("busch_a", 7, groesse=1.1),
    lambda: busch("busch_b", 8, groesse=0.8, ballen_zahl=3),
]


def bauen():
    szene = bpy.data.scenes.get("Natur") or bpy.data.scenes.new("Natur")
    alt = bpy.data.collections.get("Natur")
    if alt:
        for ob in list(alt.objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.collections.remove(alt)
    sammlung = bpy.data.collections.new("Natur")
    szene.collection.children.link(sammlung)
    obs = []
    # zwei Stufen: fein (Nahaufnahme, Stiltest) und „_fern“ (Wald mit Hunderten Bäumen, ~1/10 Dreiecke)
    for zeile, (endung, ballen, kegel) in enumerate((("", 3, 16), ("_fern", 1, 10))):
        FEINHEIT.update(ballen=ballen, kegel=kegel)
        for i, bau in enumerate(VARIANTEN):
            # je Variante eine Untersammlung, damit sie einzeln exportiert werden kann
            name = f"glb_{i}{endung}"
            teil = bpy.data.collections.get(name) or bpy.data.collections.new(name)
            sammlung.children.link(teil)
            g = bau()
            g.name += endung
            ob = g.fertig(teil)
            ob.location = (i * 7.0, zeile * 8.0, 0)
            obs.append((ob, teil))
    return szene, obs


def exportieren(szene, obs):
    """Exportiert jede Variante über ihre Untersammlung (ohne Auswahl – stabil im Hintergrund)."""
    AUSGABE.mkdir(parents=True, exist_ok=True)
    ebene = szene.view_layers[0]
    natur = ebene.layer_collection.children["Natur"]
    for ob, teil in obs:
        ebene.active_layer_collection = natur.children[teil.name]
        ort = ob.location.copy()
        ob.location = (0, 0, 0)  # Ursprung = Stammfuß
        with bpy.context.temp_override(scene=szene, view_layer=ebene):
            bpy.ops.export_scene.gltf(
                filepath=str(AUSGABE / f"{ob.name}.glb"),
                export_format="GLB",
                use_active_collection=True,
                use_active_scene=True,
                export_apply=True,
                export_yup=True,
            )
        ob.location = ort
        print("exportiert:", ob.name)


if __name__ == "__main__":
    szene, obs = bauen()
    exportieren(szene, obs)
    if bpy.app.background:
        bpy.ops.wm.save_as_mainfile(filepath=str(REPO / "blender" / "natur" / "baeume.blend"))
