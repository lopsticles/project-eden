"""Dorfbewohner im Stil des Zielbilds (docs/zielbild.png), als Gliederpuppen.

Jede Figur besteht aus getrennten Teilen mit Drehpunkt am Gelenk:
  <figur>_rumpf (Hüfte), <figur>_kopf (Hals), <figur>_rock (Hüfte; Rock, Kittelsaum, Schürze – fehlt ohne),
  <figur>_arm_l/_arm_r (Schulter) → <figur>_unterarm_l/_r (Ellbogen),
  <figur>_bein_l/_bein_r (Hüfte) → <figur>_unterschenkel_l/_r (Knie)
unter einem leeren Wurzelobjekt <figur>. So kann Godot gehen, arbeiten und stehen ohne Skelett
animieren (godot/gemeinsam/figur.gd). Blickrichtung: −y in Blender = +z in Godot.

Materialnamen „rolle:farbe“ (z. B. „oberteil:leinen“): Godot färbt die Rollen haut, haar, oberteil,
hose, rock, schuerze, weste, hut und tuch je Bewohner um – so sieht trotz weniger Modelle jeder
anders aus. Materialien ohne Rolle (Schuhe, Augen, Leder, Stroh …) bleiben, wie sie sind.

Jede Figur wird als eigenes GLB nach godot/modelle/figuren/ exportiert. Ausführen:
  blender --background --python blender/figuren/figuren.py
"""

import itertools
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

REPO = Path(__file__).resolve().parents[2] if "__file__" in globals() else Path(r"D:\Projekte\Eden")
AUSGABE = REPO / "godot" / "modelle" / "figuren"


def _lin(c):
    out = []
    for v in c:
        v /= 255
        out.append(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)


FARBEN = {
    "haut_hell": (236, 190, 156), "haut_mittel": (214, 160, 120), "haut_dunkel": (150, 100, 70),
    "haar_rot": (150, 70, 36), "haar_braun": (92, 58, 34), "haar_dunkel": (48, 34, 26),
    "haar_grau": (170, 164, 156), "haar_blond": (206, 164, 90),
    "leinen": (232, 220, 196), "weiss": (244, 240, 230), "gruen": (86, 112, 70),
    "blau": (70, 96, 130), "rot": (168, 62, 48), "braun": (110, 74, 46), "braun_dunkel": (74, 50, 34),
    "leder": (120, 78, 44), "grau": (110, 108, 104), "ocker": (190, 140, 70), "stroh": (214, 176, 100),
    "schuh": (60, 42, 30), "auge": (30, 24, 22), "wange": (232, 160, 140), "mund": (150, 70, 62),
    "metall": (150, 146, 136),
}


def material(name):
    """`name` = „farbe“ oder „rolle:farbe“ (Rolle für das Umfärben in Godot)."""
    farbe = name.split(":")[-1]
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = _lin(FARBEN[farbe])
    bsdf.inputs["Roughness"].default_value = 0.8
    m.diffuse_color = _lin(FARBEN[farbe])
    return m


class Teil:
    """Ein beweglicher Körperteil; Koordinaten im Figurenraum, Drehpunkt = Gelenk."""

    def __init__(self, name, drehpunkt):
        self.name = name
        self.drehpunkt = Vector(drehpunkt)
        self.bm = bmesh.new()
        self.mats = []

    def _faerben(self, verts, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        idx = self.mats.index(mat)
        for f in {f for v in verts for f in v.link_faces}:
            f.material_index = idx
            f.smooth = True

    def kugel(self, mitte, radien, mat, weg=None, unterteilung=3):
        """Ellipsoid; `weg(co)` → True entfernt Ecken (für Haare, Kappen)."""
        geo = bmesh.ops.create_icosphere(self.bm, subdivisions=unterteilung, radius=1.0)
        verts = geo["verts"]
        r = Vector(radien)
        for v in verts:
            v.co = Vector((v.co.x * r.x, v.co.y * r.y, v.co.z * r.z)) + Vector(mitte)
        if weg:
            loeschen = [v for v in verts if weg(v.co)]
            bmesh.ops.delete(self.bm, geom=loeschen, context="VERTS")
            verts = [v for v in verts if v.is_valid]
        self._faerben(verts, mat)

    def zylinder(self, a, b, r0, r1, mat, segmente=12):
        a, b = Vector(a), Vector(b)
        d = b - a
        geo = bmesh.ops.create_cone(
            self.bm, cap_ends=True, segments=segmente, radius1=r0, radius2=r1, depth=d.length
        )
        rot = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()
        bmesh.ops.transform(self.bm, matrix=Matrix.Translation((a + b) / 2) @ rot, verts=geo["verts"])
        self._faerben(geo["verts"], mat)

    def drehkoerper(self, profil, mat, *, mitte=(0.0, 0.0), tiefe=1.0, segmente=24, falten=0,
                    falten_tiefe=0.0, bogen=None, deckel=True):
        """Rotationskörper um die Hochachse: `profil` = [(z, radius), …] von oben nach unten.
        `tiefe` staucht vorne/hinten (ovaler Querschnitt), `falten` wellt den Rand (Rock),
        `bogen` = (von, bis) im Bogenmaß, 0 = vorne (−y) – nur ein Teil des Umfangs (Schürze, Weste)."""
        offen = bogen is not None
        von, bis = bogen if offen else (0.0, 2 * math.pi)
        n = segmente if not offen else max(2, segmente)
        ringe = []
        for z, r in profil:
            ring = []
            schritte = n + 1 if offen else n
            for i in range(schritte):
                w = von + (bis - von) * i / n
                rr = r
                if falten:
                    # Falten werden nach unten tiefer
                    anteil = (profil[0][0] - z) / max(1e-6, profil[0][0] - profil[-1][0])
                    rr = r * (1 + falten_tiefe * anteil * math.sin(w * falten))
                ring.append(self.bm.verts.new((mitte[0] + rr * math.sin(w), mitte[1] - rr * tiefe * math.cos(w), z)))
            ringe.append(ring)
        flaechen = []
        breite = len(ringe[0])
        for a, b in itertools.pairwise(ringe):
            for i in range(breite - 1 if offen else breite):
                j = (i + 1) % breite
                flaechen.append(self.bm.faces.new((a[i], a[j], b[j], b[i])))
        if deckel and not offen:
            for ring, z in ((ringe[0], profil[0][0]), (ringe[-1], profil[-1][0])):
                m = self.bm.verts.new((mitte[0], mitte[1], z))
                for i in range(breite):
                    f = self.bm.faces.new((ring[i], ring[(i + 1) % breite], m))
                    flaechen.append(f)
        bmesh.ops.recalc_face_normals(self.bm, faces=flaechen)
        alle = [v for ring in ringe for v in ring]
        self._faerben(alle, mat)
        return flaechen

    def quader(self, mitte, groesse, mat, rot_x=0.0):
        geo = bmesh.ops.create_cube(self.bm, size=1.0)
        m = Matrix.Translation(Vector(mitte)) @ Matrix.Rotation(rot_x, 4, "X") @ Matrix.Diagonal((*groesse, 1))
        bmesh.ops.transform(self.bm, matrix=m, verts=geo["verts"])
        self._faerben(geo["verts"], mat)

    def fertig(self, sammlung, eltern, eltern_drehpunkt=None):
        bmesh.ops.translate(self.bm, vec=-self.drehpunkt, verts=self.bm.verts)
        me = bpy.data.meshes.get(self.name)
        if me:
            bpy.data.meshes.remove(me)
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(material(m))
        ob = bpy.data.objects.new(self.name, me)
        ob.parent = eltern
        ob.location = self.drehpunkt - (eltern_drehpunkt or Vector((0, 0, 0)))
        sammlung.objects.link(ob)
        return ob


# Maße des Erwachsenen (1,0 ≈ 1,72 m); godot/gemeinsam/figur.gd hängt an den Gelenken
HUEFTE, KNIE, SCHULTER, ELLBOGEN, HALS = 0.86, 0.49, 1.36, 1.1, 1.46


def figur(name, sammlung, *, haut, haar, frisur, oberteil, hose, rock=None, schuerze=None,
          weste=None, hut=None, bart=None, aermel="lang", guertel=True, kittel=False,
          statur="normal", groesse=1.0):
    """Baut eine Figur. Alle Maße für 1,0 = Erwachsener; `groesse` skaliert (Kind).
    `statur`: schlank, normal, kraeftig, bauchig. `bart`: voll, lang, kinn, schnauzer.
    Die erste Fläche des Rumpfs ist das Oberteil (Godot färbt den Babybauch danach)."""
    wurzel = bpy.data.objects.new(name, None)
    sammlung.objects.link(wurzel)
    s = groesse
    b = {"schlank": 0.92, "normal": 1.0, "kraeftig": 1.12, "bauchig": 1.06}[statur]  # Breite des Rumpfs
    dick = {"schlank": 0.92, "normal": 1.0, "kraeftig": 1.15, "bauchig": 1.05}[statur]  # Glieder
    haut, haar = f"haut:{haut}", f"haar:{haar}"
    hose = f"hose:{hose}"
    ober = f"oberteil:{oberteil}"
    fertig = []  # (Teil, Eltern-Teil oder None)

    def p(*werte, br=1.0):  # Profil skalieren: (z, r), …
        return [(z * s, r * s * br) for z, r in werte]

    def v(x, y, z):
        return Vector((x * s, y * s, z * s))

    # Beine: Oberschenkel (Drehpunkt Hüfte) und Unterschenkel mit Stiefel (Drehpunkt Knie)
    for seite, x in (("l", 0.1), ("r", -0.1)):
        x *= b
        o = Teil(f"{name}_bein_{seite}", v(x, 0, HUEFTE))
        o.drehkoerper(p((0.88, 0.075), (0.84, 0.088), (0.7, 0.08), (0.56, 0.07), (0.47, 0.066), br=dick),
                      hose, mitte=(x * s, 0), tiefe=0.95, segmente=14)
        u = Teil(f"{name}_unterschenkel_{seite}", v(x, 0, KNIE))
        u.kugel(v(x, -0.004, KNIE), (0.064 * s * dick, 0.064 * s * dick, 0.06 * s), hose, unterteilung=2)
        u.drehkoerper(p((0.5, 0.066), (0.46, 0.066), (0.3, 0.056), (0.2, 0.054), br=dick), hose,
                      mitte=(x * s, 0), tiefe=0.95, segmente=14)
        u.drehkoerper(p((0.23, 0.058), (0.12, 0.06), (0.06, 0.062), (0.0, 0.062)), "schuh",
                      mitte=(x * s, -0.005 * s), segmente=14)
        u.kugel(v(x, -0.06, 0.045), (0.06 * s, 0.1 * s, 0.05 * s), "schuh")
        fertig += [(o, None), (u, o)]

    # Rumpf (Drehpunkt Hüfte): schmale Taille, breitere Brust und Schultern
    r = Teil(f"{name}_rumpf", v(0, 0, HUEFTE))
    if rock:  # Mieder: Taille enger, darunter verschwindet das Oberteil im Rock
        profil = p((1.45, 0.07), (1.43, 0.15), (1.39, 0.205), (1.3, 0.212), (1.18, 0.19), (1.06, 0.162),
                   (1.0, 0.156), (0.94, 0.155), (0.88, 0.15), br=b)
    else:
        profil = p((1.45, 0.07), (1.43, 0.15), (1.39, 0.205), (1.3, 0.215), (1.18, 0.198), (1.04, 0.172),
                   (0.95, 0.178), (0.87, 0.184), (0.83, 0.165), br=b)
    r.drehkoerper(profil, ober, tiefe=0.72, segmente=24)
    if statur == "bauchig":
        r.kugel(v(0, -0.05, 1.03), (0.2 * s, 0.17 * s, 0.2 * s), ober)
    kragen = "weiss" if oberteil != "weiss" else "leinen"
    r.drehkoerper(p((1.455, 0.075), (1.425, 0.115), (1.41, 0.12)), kragen, tiefe=0.8, segmente=18)
    r.zylinder(v(0, 0, 1.4), v(0, 0, 1.5), 0.055 * s, 0.05 * s, haut)  # Hals
    if weste:
        # offene Weste: vorne ein Spalt
        r.drehkoerper(p((1.42, 0.17), (1.38, 0.215), (1.3, 0.226), (1.18, 0.21), (1.04, 0.185), (0.93, 0.19),
                        br=b * (1.08 if statur == "bauchig" else 1.0)),
                      f"weste:{weste}", tiefe=0.74, segmente=22, bogen=(0.35, 2 * math.pi - 0.35))
    # Rock, Kittelsaum und Schürzen hängen an einem eigenen Teil (Drehpunkt Hüfte): beugt sich der
    # Oberkörper, bleibt der Rock hängen und folgt nur den Beinen (godot/gemeinsam/figur.gd)
    unten = Teil(f"{name}_rock", v(0, 0, HUEFTE))
    if kittel and not rock:
        # Kittel: das Oberteil reicht als kurzer, weiter Saum bis über die Oberschenkel
        unten.drehkoerper(p((0.97, 0.185), (0.9, 0.2), (0.76, 0.22), (0.64, 0.235), br=b), ober,
                      tiefe=0.85, segmente=28, falten=7, falten_tiefe=0.05)
    if rock:
        # Glockenrock mit Falten, Bund in Rockfarbe
        # oben schmaler als das Mieder und darunter verborgen: kein Absatz an der Taille
        unten.drehkoerper(p((1.03, 0.12), (1.0, 0.15), (0.96, 0.172), (0.9, 0.198), (0.78, 0.235), (0.55, 0.28),
                            (0.32, 0.32), (0.16, 0.345), (0.12, 0.35), br=b), f"rock:{rock}", tiefe=0.85,
                          segmente=36, falten=9, falten_tiefe=0.07)
    elif guertel:
        r.drehkoerper(p((0.955, 0.186), (0.9, 0.197), (0.82, 0.19), br=b * (1.06 if kittel else 1.0)),
                      "leder", tiefe=0.74, segmente=24)
        r.quader(v(0, -0.142 * b * (1.06 if kittel else 1.0), 0.91), (0.06 * s, 0.015 * s, 0.05 * s), "metall")
    if schuerze == "leder":  # Lederschürze des Schmieds: von der Brust bis zum Knie
        r.drehkoerper(p((1.32, 0.2), (1.18, 0.21), (1.02, 0.19), (0.9, 0.205), (0.6, 0.215), (0.48, 0.215), br=b),
                      "leder", tiefe=0.8, segmente=12, bogen=(-0.95, 0.95))
        for x in (0.11, -0.11):  # Träger über die Schultern
            r.zylinder(v(x, -0.12, 1.31), v(x * 1.1, 0.0, 1.44), 0.016 * s, 0.016 * s, "leder", 6)
    elif schuerze and rock:
        # liegt außen auf dem Rock, mit Bund und Bändern
        unten.drehkoerper(p((0.955, 0.18), (0.9, 0.205), (0.78, 0.241), (0.55, 0.288), (0.3, 0.33), br=b),
                          f"schuerze:{schuerze}", tiefe=0.87, segmente=12, bogen=(-0.85, 0.85), falten=5,
                          falten_tiefe=0.025)
        unten.drehkoerper(p((0.985, 0.166), (0.955, 0.181), br=b), f"schuerze:{schuerze}", tiefe=0.87, segmente=28)
    elif schuerze:  # Männer: Vorbinder von der Hüfte bis übers Knie
        unten.drehkoerper(p((0.97, 0.2), (0.8, 0.215), (0.6, 0.22), (0.45, 0.22), br=b * (1.1 if statur == "bauchig" else 1.0)),
                      f"schuerze:{schuerze}", tiefe=0.82, segmente=12, bogen=(-0.9, 0.9))
    fertig.append((r, None))
    if unten.bm.verts:
        fertig.append((unten, None))
    else:
        unten.bm.free()

    # Arme: Oberarm (Drehpunkt Schulter) und Unterarm mit Hand (Drehpunkt Ellbogen)
    for seite, x in (("l", 0.24), ("r", -0.24)):
        x *= b
        schulter = v(x, 0, 1.37)
        ellbogen = v(x * 1.08, 0.03, ELLBOGEN)
        hand = v(x * 1.12, -0.03, 0.86)
        o = Teil(f"{name}_arm_{seite}", v(x, 0, SCHULTER))
        o.kugel(schulter - Vector((x * 0.08 * s, 0, 0)), (0.062 * s * dick,) * 3, ober)
        o.zylinder(schulter - Vector((x * 0.08 * s, 0, 0)), ellbogen, 0.06 * s * dick, 0.054 * s * dick, ober)
        u = Teil(f"{name}_unterarm_{seite}", ellbogen)
        u.kugel(ellbogen, (0.056 * s * dick,) * 3, ober if aermel == "lang" else haut, unterteilung=2)
        handgelenk = hand + Vector((0, 0, 0.065 * s))
        if aermel == "lang":
            u.zylinder(ellbogen, handgelenk, 0.054 * s * dick, 0.05 * s * dick, ober)
            u.zylinder(handgelenk + Vector((0, 0, 0.025 * s)), handgelenk - Vector((0, 0, 0.005 * s)),
                       0.054 * s * dick, 0.054 * s * dick, ober)  # Bündchen
        else:  # hochgekrempelt: Wulst am Ellbogen, Unterarm nackt
            o.zylinder(ellbogen + Vector((0, 0, 0.03 * s)), ellbogen - Vector((0, 0, 0.02 * s)),
                       0.064 * s * dick, 0.062 * s * dick, ober)
            u.zylinder(ellbogen, handgelenk, 0.046 * s * dick, 0.038 * s * dick, haut)
        u.kugel(hand, (0.042 * s, 0.034 * s, 0.062 * s), haut)
        u.kugel(hand + Vector((-x / abs(x) * 0.005 * s, -0.035 * s, 0.025 * s)),
                (0.016 * s, 0.022 * s, 0.03 * s), haut, unterteilung=2)  # Daumen
        fertig += [(o, None), (u, o)]

    # Kopf (Drehpunkt Hals)
    k = Teil(f"{name}_kopf", v(0, 0, HALS))
    kz = 1.62 * s
    k.kugel((0, 0, kz), (0.15 * s, 0.15 * s, 0.16 * s), haut)
    for x in (0.052, -0.052):
        k.kugel((x * s, -0.138 * s, kz + 0.015 * s), (0.018 * s, 0.01 * s, 0.024 * s), "auge", unterteilung=2)
        k.kugel((x * 1.05 * s, -0.142 * s, kz + 0.058 * s), (0.03 * s, 0.008 * s, 0.009 * s), haar,
                unterteilung=2)  # Brauen
        k.kugel((x * 1.65 * s, -0.118 * s, kz - 0.03 * s), (0.024 * s, 0.008 * s, 0.016 * s), "wange", unterteilung=2)
    k.kugel((0, -0.152 * s, kz - 0.015 * s), (0.02 * s, 0.024 * s, 0.027 * s), haut, unterteilung=2)  # Nase
    k.kugel((0, -0.142 * s, kz - 0.068 * s), (0.028 * s, 0.007 * s, 0.008 * s), "mund", unterteilung=2)
    for x in (0.15, -0.15):  # Ohren
        k.kugel((x * s, 0, kz), (0.02 * s, 0.035 * s, 0.045 * s), haut, unterteilung=2)

    def haarschnitt(co):
        # Gesicht frei lassen: vorne unterhalb der Stirn weg
        return co.y < -0.05 * s and co.z < kz + 0.07 * s

    behaart = frisur in ("kurz", "dutt", "lang", "zopf", "pferdeschwanz", "locken", "halblang")
    if behaart:
        k.kugel((0, 0.015 * s, kz + 0.025 * s), (0.163 * s, 0.165 * s, 0.17 * s), haar, weg=haarschnitt)
    if behaart and hut not in ("tuch", "haube") and frisur != "locken":
        # Stirnfransen: ein flacher, seitlich gescheitelter Schwung über der Stirn
        k.kugel((0.025 * s, -0.112 * s, kz + 0.078 * s), (0.12 * s, 0.055 * s, 0.045 * s), haar)
    if frisur == "dutt":
        k.kugel((0, 0.12 * s, kz + 0.09 * s), (0.085 * s, 0.075 * s, 0.08 * s), haar)
        k.zylinder((0, 0.07 * s, kz + 0.11 * s), (0, 0.09 * s, kz + 0.1 * s), 0.055 * s, 0.055 * s, "braun_dunkel", 12)
    if frisur == "lang":
        k.kugel((0, 0.07 * s, kz - 0.12 * s), (0.155 * s, 0.095 * s, 0.19 * s), haar)
        for x in (0.13, -0.13):  # Strähnen neben dem Gesicht
            k.kugel((x * s, -0.04 * s, kz - 0.08 * s), (0.04 * s, 0.05 * s, 0.13 * s), haar, unterteilung=2)
    if frisur == "halblang":  # bis zum Kragen, hinten und an den Seiten
        k.kugel((0, 0.06 * s, kz - 0.06 * s), (0.162 * s, 0.11 * s, 0.13 * s), haar)
    if frisur == "zopf":  # geflochtener Zopf den Rücken hinunter
        for i in range(7):
            k.kugel((0, (0.15 + 0.012 * i) * s, kz - (0.05 + 0.06 * i) * s),
                    (0.045 * s * (1 - i * 0.06), 0.04 * s, 0.045 * s), haar, unterteilung=2)
        k.zylinder((0, 0.24 * s, kz - 0.46 * s), (0, 0.24 * s, kz - 0.49 * s), 0.025 * s, 0.025 * s, "rot", 8)
    if frisur == "pferdeschwanz":
        k.kugel((0, 0.15 * s, kz + 0.05 * s), (0.05 * s, 0.05 * s, 0.05 * s), haar, unterteilung=2)
        k.kugel((0, 0.2 * s, kz - 0.1 * s), (0.055 * s, 0.05 * s, 0.16 * s), haar)
    if frisur == "locken":  # viele kleine Locken über dem Schädel
        for i in range(26):
            w = i * 2.39996  # goldener Winkel
            h = 1 - (i + 0.5) / 26 * 1.1
            rr = math.sqrt(max(0.0, 1 - h * h))
            pos = Vector((math.cos(w) * rr * 0.16, math.sin(w) * rr * 0.16 + 0.015, h * 0.17 + 0.03)) * s
            pos.z += kz
            if pos.y < -0.05 * s and pos.z < kz + 0.08 * s:
                continue
            k.kugel(pos, (0.05 * s,) * 3, haar, unterteilung=1)
    if frisur == "glatze":
        k.kugel((0, 0.03 * s, kz - 0.02 * s), (0.158 * s, 0.155 * s, 0.13 * s), haar,
                weg=lambda co: co.y < 0.0 * s or co.z > kz + 0.04 * s)
    if bart in ("voll", "lang"):
        lang = bart == "lang"
        k.kugel((0, -0.085 * s, kz - (0.13 if lang else 0.1) * s),
                (0.125 * s, 0.095 * s, (0.15 if lang else 0.11) * s), haar,
                weg=lambda co: co.z > kz - 0.045 * s)
    if bart == "kinn":
        k.kugel((0, -0.12 * s, kz - 0.13 * s), (0.05 * s, 0.045 * s, 0.06 * s), haar, unterteilung=2)
    if bart:
        k.kugel((0, -0.15 * s, kz - 0.05 * s), (0.055 * s, 0.018 * s, 0.016 * s), haar, unterteilung=2)  # Schnauzer
    if hut == "stroh":
        # breite, leicht hängende Krempe und runde Krone mit Band
        k.drehkoerper([(kz + 0.125 * s, 0.15 * s), (kz + 0.105 * s, 0.24 * s), (kz + 0.075 * s, 0.32 * s),
                       (kz + 0.06 * s, 0.31 * s), (kz + 0.09 * s, 0.22 * s), (kz + 0.105 * s, 0.15 * s)],
                      "stroh", segmente=28)
        k.drehkoerper([(kz + 0.24 * s, 0.02 * s), (kz + 0.235 * s, 0.1 * s), (kz + 0.2 * s, 0.14 * s),
                       (kz + 0.1 * s, 0.155 * s)], "stroh", segmente=22)
        k.drehkoerper([(kz + 0.15 * s, 0.153 * s), (kz + 0.115 * s, 0.158 * s)], "braun", segmente=22)
    elif hut == "kappe":
        k.kugel((0, 0.01 * s, kz + 0.05 * s), (0.168 * s, 0.168 * s, 0.145 * s), "hut:braun_dunkel",
                weg=lambda co: co.z < kz + 0.04 * s)
        k.drehkoerper([(kz + 0.06 * s, 0.17 * s), (kz + 0.035 * s, 0.175 * s)], "hut:braun_dunkel", segmente=22)
    elif hut == "filz":  # Filzhut: schmale Krempe, flache Krone mit Delle
        k.drehkoerper([(kz + 0.1 * s, 0.16 * s), (kz + 0.09 * s, 0.24 * s), (kz + 0.075 * s, 0.25 * s),
                       (kz + 0.08 * s, 0.16 * s)], "hut:grau", segmente=26)
        k.drehkoerper([(kz + 0.22 * s, 0.03 * s), (kz + 0.235 * s, 0.11 * s), (kz + 0.2 * s, 0.15 * s),
                       (kz + 0.09 * s, 0.162 * s)], "hut:grau", segmente=22)
        k.drehkoerper([(kz + 0.135 * s, 0.158 * s), (kz + 0.1 * s, 0.163 * s)], "braun_dunkel", segmente=22)
    elif hut == "muetze":  # Zipfelmütze, Spitze nach hinten gekippt
        k.drehkoerper([(kz + 0.07 * s, 0.172 * s), (kz + 0.025 * s, 0.175 * s)], "hut:rot", segmente=22)
        k.kugel((0, 0.01 * s, kz + 0.05 * s), (0.168 * s, 0.168 * s, 0.13 * s), "hut:rot",
                weg=lambda co: co.z < kz + 0.06 * s)
        for i, (y, z, rr) in enumerate([(0.03, 0.17, 0.12), (0.08, 0.22, 0.085), (0.15, 0.24, 0.055),
                                         (0.21, 0.22, 0.035)]):
            k.kugel((0, y * s, kz + z * s), (rr * s,) * 3, "hut:rot", unterteilung=2 if i else 3)
    elif hut == "tuch":
        k.kugel((0, 0.015 * s, kz + 0.025 * s), (0.17 * s, 0.17 * s, 0.178 * s), "tuch:weiss", weg=haarschnitt)
        k.kugel((0, 0.15 * s, kz - 0.02 * s), (0.06 * s, 0.05 * s, 0.07 * s), "tuch:weiss", unterteilung=2)  # Knoten
    elif hut == "haube":  # Haube: umrahmt das Gesicht, hinten über den Hinterkopf
        k.kugel((0, 0.03 * s, kz + 0.02 * s), (0.178 * s, 0.18 * s, 0.185 * s), "tuch:weiss",
                weg=lambda co: co.y < -0.08 * s and co.z < kz + 0.11 * s)
    fertig.append((k, None))

    for t, eltern in fertig:
        if eltern is None:
            t.fertig(sammlung, wurzel)
        else:
            t.fertig(sammlung, bpy.data.objects[eltern.name], eltern.drehpunkt)
    return wurzel


# Godot wählt das Modell nach Geschlecht und Alter und färbt es je Bewohner um (bewohner.gd);
# die Farben hier sind nur die Grundfarben. Die Namen sind dort aufgeführt.
FIGUREN = [
    # Männer
    {"name": "bauer", "haut": "haut_mittel", "haar": "haar_braun", "frisur": "kurz", "oberteil": "leinen",
         "hose": "braun", "weste": "braun_dunkel", "hut": "stroh", "aermel": "kurz"},
    {"name": "schmied", "haut": "haut_mittel", "haar": "haar_dunkel", "frisur": "glatze", "oberteil": "grau",
         "hose": "braun_dunkel", "schuerze": "leder", "bart": "voll", "aermel": "kurz", "statur": "kraeftig"},
    {"name": "alter", "haut": "haut_hell", "haar": "haar_grau", "frisur": "kurz", "oberteil": "blau",
         "hose": "grau", "bart": "voll", "hut": "kappe"},
    {"name": "holzfaeller", "haut": "haut_hell", "haar": "haar_rot", "frisur": "halblang", "oberteil": "rot",
         "hose": "braun_dunkel", "bart": "voll", "aermel": "kurz", "statur": "kraeftig"},
    {"name": "hirte", "haut": "haut_mittel", "haar": "haar_braun", "frisur": "halblang", "oberteil": "braun",
         "hose": "leinen", "kittel": True, "hut": "filz", "statur": "schlank"},
    {"name": "knecht", "haut": "haut_dunkel", "haar": "haar_dunkel", "frisur": "locken", "oberteil": "leinen",
         "hose": "blau", "aermel": "kurz", "statur": "schlank"},
    {"name": "zimmermann", "haut": "haut_hell", "haar": "haar_blond", "frisur": "kurz", "oberteil": "gruen",
         "hose": "braun", "weste": "leder", "bart": "kinn", "hut": "muetze"},
    {"name": "wirt", "haut": "haut_hell", "haar": "haar_braun", "frisur": "glatze", "oberteil": "weiss",
         "hose": "braun_dunkel", "schuerze": "leinen", "bart": "schnauzer", "statur": "bauchig"},
    {"name": "greis", "haut": "haut_mittel", "haar": "haar_grau", "frisur": "glatze", "oberteil": "ocker",
         "hose": "grau", "bart": "lang", "kittel": True, "statur": "schlank"},
    # Frauen
    {"name": "baeuerin", "haut": "haut_hell", "haar": "haar_rot", "frisur": "dutt", "oberteil": "leinen",
         "hose": "leinen", "rock": "blau", "schuerze": "weiss"},
    {"name": "magd", "haut": "haut_dunkel", "haar": "haar_dunkel", "frisur": "lang", "oberteil": "ocker",
         "hose": "leinen", "rock": "gruen", "schuerze": "leinen", "hut": "tuch"},
    {"name": "alte", "haut": "haut_hell", "haar": "haar_grau", "frisur": "dutt", "oberteil": "braun",
         "hose": "grau", "rock": "grau", "schuerze": "weiss"},
    {"name": "weberin", "haut": "haut_hell", "haar": "haar_blond", "frisur": "zopf", "oberteil": "weiss",
         "hose": "leinen", "rock": "rot", "weste": "braun_dunkel", "statur": "schlank"},
    {"name": "hirtin", "haut": "haut_mittel", "haar": "haar_braun", "frisur": "pferdeschwanz", "oberteil": "gruen",
         "hose": "leinen", "rock": "braun", "aermel": "kurz"},
    {"name": "wirtin", "haut": "haut_hell", "haar": "haar_braun", "frisur": "dutt", "oberteil": "blau",
         "hose": "leinen", "rock": "braun", "schuerze": "weiss", "hut": "haube", "statur": "kraeftig"},
    {"name": "sammlerin", "haut": "haut_dunkel", "haar": "haar_dunkel", "frisur": "locken", "oberteil": "rot",
         "hose": "leinen", "rock": "ocker", "aermel": "kurz", "statur": "schlank"},
    {"name": "kraeuterfrau", "haut": "haut_mittel", "haar": "haar_grau", "frisur": "lang", "oberteil": "gruen",
         "hose": "leinen", "rock": "braun", "weste": "braun_dunkel", "statur": "bauchig"},
    # Kinder (Phase 8): Godot skaliert sie nach Alter und vergrößert den Kopf
    {"name": "kind", "haut": "haut_hell", "haar": "haar_blond", "frisur": "kurz", "oberteil": "rot",
         "hose": "braun", "groesse": 0.62},
    {"name": "junge", "haut": "haut_dunkel", "haar": "haar_dunkel", "frisur": "kurz", "oberteil": "gruen",
         "hose": "leinen", "groesse": 0.62},
    {"name": "junge2", "haut": "haut_mittel", "haar": "haar_braun", "frisur": "locken", "oberteil": "blau",
         "hose": "braun", "kittel": True, "hut": "muetze", "groesse": 0.62},
    {"name": "maedchen", "haut": "haut_hell", "haar": "haar_braun", "frisur": "lang", "oberteil": "leinen",
         "hose": "leinen", "rock": "rot", "groesse": 0.62},
    {"name": "maedchen2", "haut": "haut_mittel", "haar": "haar_rot", "frisur": "dutt", "oberteil": "ocker",
         "hose": "leinen", "rock": "blau", "groesse": 0.62},
    {"name": "maedchen3", "haut": "haut_hell", "haar": "haar_blond", "frisur": "zopf", "oberteil": "weiss",
         "hose": "leinen", "rock": "gruen", "schuerze": "leinen", "groesse": 0.62},
]


def bauen():
    szene = bpy.data.scenes.get("Figuren") or bpy.data.scenes.new("Figuren")
    alt = bpy.data.collections.get("Figuren")
    if alt:
        for c in list(alt.children):
            for ob in list(c.objects):
                bpy.data.objects.remove(ob, do_unlink=True)
            bpy.data.collections.remove(c)
        bpy.data.collections.remove(alt)
    figuren = bpy.data.collections.new("Figuren")
    szene.collection.children.link(figuren)
    ergebnis = []
    for i, spec in enumerate(FIGUREN):
        teil = bpy.data.collections.new(f"fig_{spec['name']}")
        figuren.children.link(teil)
        wurzel = figur(sammlung=teil, **spec)
        wurzel.location = (i * 1.2, 0, 0)
        ergebnis.append((wurzel, teil))
    return szene, ergebnis


def exportieren(szene, liste):
    AUSGABE.mkdir(parents=True, exist_ok=True)
    ebene = szene.view_layers[0]
    oben = ebene.layer_collection.children["Figuren"]
    for wurzel, teil in liste:
        ebene.active_layer_collection = oben.children[teil.name]
        ort = wurzel.location.copy()
        wurzel.location = (0, 0, 0)
        with bpy.context.temp_override(scene=szene, view_layer=ebene):
            bpy.ops.export_scene.gltf(
                filepath=str(AUSGABE / f"{wurzel.name}.glb"),
                export_format="GLB",
                use_active_collection=True,
                use_active_scene=True,
                export_apply=True,
                export_yup=True,
            )
        wurzel.location = ort
        print("exportiert:", wurzel.name)


if __name__ == "__main__":
    szene, liste = bauen()
    exportieren(szene, liste)
    if bpy.app.background:
        bpy.ops.wm.save_as_mainfile(filepath=str(REPO / "blender" / "figuren" / "figuren.blend"))
