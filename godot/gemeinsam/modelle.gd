class_name Modelle
## Hilfen zum Laden der Modelle: einzelnes Mesh aus einem GLB (für MultiMesh), Kenney-Farben auf
## die warme Palette des Zielbilds umfärben, Vertexfarben der eigenen Modelle richtig einstellen.

const KENNEY := "res://modelle/kenney_nature-kit/"
const NATUR := "res://modelle/natur/"
const K := 3.2  # Maßstab Kenney → Meter (eine Kenney-Kachel ≈ 3,2 m; Zaun ≈ 1,1 m)

# Kenney-Farben (kühles Mint/Lachs) → warme Palette, nach Materialname
const PALETTE := {
	"grass": Color(0.54, 0.66, 0.24), "leafsGreen": Color(0.4, 0.55, 0.19),
	"leafsDark": Color(0.27, 0.4, 0.14), "leafsFall": Color(0.86, 0.56, 0.2),
	"dirt": Color(0.56, 0.41, 0.26), "dirtDark": Color(0.43, 0.31, 0.19),
	"stone": Color(0.63, 0.59, 0.53), "stoneDark": Color(0.49, 0.46, 0.41),
	"woodBark": Color(0.4, 0.27, 0.17), "woodBarkDark": Color(0.3, 0.2, 0.12),
	"wood": Color(0.6, 0.42, 0.25), "woodDark": Color(0.4, 0.27, 0.16),
	"woodInner": Color(0.82, 0.67, 0.46), "colorRed": Color(0.82, 0.26, 0.2),
	"colorRedDark": Color(0.62, 0.17, 0.14), "colorPurple": Color(0.56, 0.4, 0.74),
	"colorYellow": Color(0.96, 0.76, 0.26), "_defaultMat": Color(0.86, 0.72, 0.4),
}

## Oberflächen-Strukturen (godot/texturen): nahtlose Graustufen-Kacheln mit Mittel ≈ HELL, die mit
## der Materialfarbe multipliziert werden – die Farben der Palette bleiben, dazu kommt Gewebe, Maserung,
## Borke oder Korn. Die Modelle haben keine brauchbare UV-Abwicklung, deshalb wird von drei Seiten
## projiziert (triplanar).
const TEXTUREN := {
	"leinen": preload("res://texturen/leinen.png"),
	"wolle": preload("res://texturen/wolle.png"),
	"leder": preload("res://texturen/leder.png"),
	"stroh": preload("res://texturen/stroh.png"),
	"holz": preload("res://texturen/holz.png"),
	"stein": preload("res://texturen/stein.png"),
	"rinde": preload("res://texturen/rinde.png"),
	"putz": preload("res://texturen/putz.png"),
	"filz": preload("res://texturen/filz.png"),
	"seil": preload("res://texturen/seil.png"),
	"eisen": preload("res://texturen/eisen.png"),
}
const HELL := 0.82

## Materialname → [Struktur, Kacheln je Meter] für Bauten und Natur (Weltraum-Projektion)
const STRUKTUR := {
	"stroh": ["stroh", 0.55, Color(0.84, 0.68, 0.4)], "stroh_dunkel": ["stroh", 0.55],
	"holz_dunkel": ["holz", 0.8], "holz_tuer": ["holz", 1.0],
	"stein_1": ["stein", 0.9], "stein_2": ["stein", 0.9], "stein_3": ["stein", 0.9],
	"stone": ["stein", 0.7], "stoneDark": ["stein", 0.7],
	"wood": ["holz", 1.0], "woodDark": ["holz", 1.0],
	"woodBark": ["rinde", 1.4], "woodBarkDark": ["rinde", 1.4],
	"rinde": ["rinde", 1.2], "rinde_dunkel": ["rinde", 1.2],
	"putz": ["putz", 0.6], "moertel": ["putz", 1.2], "eisen": ["eisen", 2.0],
}

static var _meshes := {}
static var _umgefaerbt := {}


## Struktur `textur` auf ein Material legen. `welt`: im Weltraum projizieren (für Feststehendes,
## unabhängig von der Skalierung); sonst im Raum des Teils, damit sie bei Bewegung mitgeht.
static func strukturieren(mat: BaseMaterial3D, textur: String, kachel: float, welt := true) -> void:
	if mat.has_meta("struktur"):
		return
	mat.set_meta("struktur", textur)
	var c := mat.albedo_color
	mat.albedo_texture = TEXTUREN[textur]
	mat.albedo_color = Color(c.r / HELL, c.g / HELL, c.b / HELL, c.a)
	mat.uv1_triplanar = true
	mat.uv1_world_triplanar = welt
	mat.uv1_triplanar_sharpness = 4.0
	mat.uv1_scale = Vector3.ONE * kachel
	mat.uv1_offset = Vector3.ZERO
	mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC


## Struktur nach Materialname (STRUKTUR), falls vorgesehen.
static func struktur_nach_name(mat: BaseMaterial3D) -> void:
	if mat and STRUKTUR.has(mat.resource_name):
		var s: Array = STRUKTUR[mat.resource_name]
		if s.size() > 2:
			mat.albedo_color = s[2]
		if mat.albedo_texture != null and not mat.has_meta("struktur"):
			# hat schon eine Abwicklung für ein Bild (Strohdach): nur das Bild tauschen, die UVs behalten
			mat.set_meta("struktur", s[0])
			var c := mat.albedo_color
			mat.albedo_texture = TEXTUREN[s[0]]
			mat.albedo_color = Color(c.r / HELL, c.g / HELL, c.b / HELL, c.a)
			mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
			return
		strukturieren(mat, s[0], s[1])


## Erstes Mesh eines GLB, mit angepassten Materialien (zwischengespeichert).
static func mesh(pfad: String) -> Mesh:
	if _meshes.has(pfad):
		return _meshes[pfad]
	var szene: Node = load(pfad).instantiate()
	var gefunden: Mesh = null
	var stapel: Array[Node] = [szene]
	while not stapel.is_empty() and gefunden == null:
		var k: Node = stapel.pop_back()
		stapel.append_array(k.get_children())
		if k is MeshInstance3D:
			gefunden = (k as MeshInstance3D).mesh
	szene.free()
	if gefunden:
		anpassen(gefunden, pfad.begins_with(NATUR))
	_meshes[pfad] = gefunden
	return gefunden


## Materialien eines Mesh anpassen: Kenney umfärben bzw. Vertexfarbe nur beim Laub.
static func anpassen(m: Mesh, eigenes := false) -> void:
	for i in m.get_surface_count():
		var mat := m.surface_get_material(i) as BaseMaterial3D
		if mat == null:
			continue
		if eigenes:
			# Godots glTF-Import setzt das Flag uneinheitlich (mal fehlt es, mal steht es bei der Rinde)
			mat.vertex_color_use_as_albedo = mat.resource_name == "laub"
			struktur_nach_name(mat)
		elif PALETTE.has(mat.resource_name):
			m.surface_set_material(i, umgefaerbt(mat))


static func umgefaerbt(mat: BaseMaterial3D) -> BaseMaterial3D:
	var name := mat.resource_name
	if not _umgefaerbt.has(name):
		var neu: BaseMaterial3D = mat.duplicate()
		neu.albedo_color = PALETTE[name]
		neu.roughness = 0.95
		struktur_nach_name(neu)
		_umgefaerbt[name] = neu
	return _umgefaerbt[name]


## Ganzes Modell als Knoten (für Einzelstücke wie Hütte, Lagerfeuer).
static func knoten(pfad: String, faktor := 1.0) -> Node3D:
	var n: Node3D = load(pfad).instantiate()
	n.scale = Vector3.ONE * faktor
	var stapel: Array[Node] = [n]
	while not stapel.is_empty():
		var k: Node = stapel.pop_back()
		stapel.append_array(k.get_children())
		if k is MeshInstance3D:
			anpassen((k as MeshInstance3D).mesh, pfad.begins_with(NATUR))
	return n


## Einfaches Material in Farbe `c`; mit `textur` zusätzlich eine Struktur (Kacheln je Meter, im Weltraum).
static func farbe(c: Color, rauheit := 0.95, textur := "", kachel := 1.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.roughness = rauheit
	if textur != "":
		strukturieren(m, textur, kachel)
	return m
