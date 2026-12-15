extends Node3D
## Gelände und Orte aus GET /api/karte (docs/schnittstelle.md).
##
## Ein Feld (fx, fy) der Karte liegt in Godot bei x = fx·FELD, z = fy·FELD (Welt-y → Godot-z).

const FELD := 2.5  # Meter je Kartenfeld

const BODEN := {
	".": Color(0.43, 0.56, 0.21), "T": Color(0.26, 0.36, 0.14), "~": Color(0.18, 0.24, 0.24),
	"=": Color(0.5, 0.38, 0.25), ":": Color(0.6, 0.46, 0.3), "\"": Color(0.46, 0.33, 0.2),
	"^": Color(0.52, 0.49, 0.43), "#": Color(0.66, 0.54, 0.38),
}

var breite := 0
var hoehe := 0
var zeilen: PackedStringArray
var orte := {}  # id → {"art", "name", "pos": Vector3}
var feuer: Array[Dictionary] = []  # {"licht": OmniLight3D, "flamme": MeshInstance3D}

var _zufall := RandomNumberGenerator.new()
var _feld_zellen := {}  # Feld-Ort-id → Array[Vector2i]
var _platz := Vector3.ZERO  # Mitte des Dorfplatzes
var gebaeude := {}  # Ort-id → Gebaeude (Phase 7, gemeinsam/gebaeude.gd)
# Stapel neben dem Lager: der erste, sobald etwas da ist, dann je ein Drittel des Ziels der
# Simulation (eden/simulation/arbeit.py: HOLZ_ZIEL 2000 „reicht für einen Winter“, STEIN_ZIEL 300)
# – vier Stapel heißt also: Ziel erreicht.
const HOLZ_ZIEL := 2000.0
const STEIN_ZIEL := 300.0
const LAGER_HOLZ := [1.0, HOLZ_ZIEL / 3.0, HOLZ_ZIEL * 2.0 / 3.0, HOLZ_ZIEL]
const LAGER_STEIN := [1.0, STEIN_ZIEL / 3.0, STEIN_ZIEL * 2.0 / 3.0, STEIN_ZIEL]
# Ortsnamen nur in der Übersicht: aus der Nähe verdecken sie Gebäude und Figuren
const SCHILD_WEG := 26.0  # näher als so viele Meter zur Kamera: unsichtbar
const SCHILD_DA := 40.0  # ab hier ganz sichtbar
var _schilder: Array[Label3D] = []
var _lager_holz: Array[MeshInstance3D] = []
var _lager_stein: Array[MeshInstance3D] = []
var _saat := {}
var gras_dichte := 1.0  # dichtes Gras um die Kamera (welt/gras.gd), 0 = aus
var _gras: Node3D
var _boden_farbe: Texture2D
var _boden_rauschen: Texture2D  # Feld-Ort-id → {"mm": MultiMesh, "basis": Array[Transform3D]}


static func welt(fx: float, fy: float) -> Vector3:
	return Vector3(fx * FELD, 0.0, fy * FELD)


func zeichen(x: int, y: int) -> String:
	if x < 0 or y < 0 or y >= hoehe or x >= breite:
		return ""
	return zeilen[y][x]


func aufbauen(karte: Dictionary) -> void:
	for kind in get_children():
		kind.queue_free()
	_zufall.seed = 4711
	breite = int(karte["breite"])
	hoehe = int(karte["hoehe"])
	zeilen = PackedStringArray(karte["zeilen"])
	_boden()
	_gras = preload("res://welt/gras.gd").new()
	_gras.dichte = gras_dichte
	add_child(_gras)
	_gras.aufbauen(self, _boden_farbe, _boden_rauschen)
	_wasser_und_bruecken()
	_wald()
	_fels()
	_wiese()
	_orte(karte["orte"])
	_felder(karte["orte"])


# --- Boden -----------------------------------------------------------------------------------
func _boden() -> void:
	# Farbe und Art je Feld als kleine Bilder; boden.gdshader verwellt die Grenzen und malt
	# Wiesenflecken, ausgetretene Wege und Ackerfurchen darauf.
	var bild := Image.create(breite, hoehe, false, Image.FORMAT_RGB8)
	var arten := Image.create(breite, hoehe, false, Image.FORMAT_RGB8)
	for y in hoehe:
		for x in breite:
			var z := zeichen(x, y)
			bild.set_pixel(x, y, BODEN.get(z, BODEN["."]))
			arten.set_pixel(x, y, Color(1.0 if z == "\"" else 0.0, 1.0 if z in [":", "#", "="] else 0.0, 0.0))
	var fein := 4
	bild.resize(breite * fein, hoehe * fein, Image.INTERPOLATE_CUBIC)
	arten.resize(breite * fein, hoehe * fein, Image.INTERPOLATE_CUBIC)
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://welt/boden.gdshader")
	_boden_farbe = ImageTexture.create_from_image(bild)
	_boden_rauschen = _rauschtextur()
	mat.set_shader_parameter("farbe", _boden_farbe)
	mat.set_shader_parameter("art", ImageTexture.create_from_image(arten))
	mat.set_shader_parameter("rauschen", _boden_rauschen)
	mat.set_shader_parameter("felder", Vector2(breite, hoehe))
	var flaeche := PlaneMesh.new()
	flaeche.size = Vector2(breite * FELD, hoehe * FELD)
	var boden := MeshInstance3D.new()
	boden.mesh = flaeche
	boden.material_override = mat
	boden.position = Vector3(breite * FELD / 2.0, 0, hoehe * FELD / 2.0)
	add_child(boden)
	# Umland außerhalb der Karte, damit kein Rand ins Leere zeigt
	var umland := MeshInstance3D.new()
	var gross := PlaneMesh.new()
	gross.size = Vector2(breite * FELD * 5, hoehe * FELD * 5)
	umland.mesh = gross
	umland.material_override = Modelle.farbe(Color(0.3, 0.4, 0.16))
	umland.position = boden.position + Vector3(0, -0.05, 0)
	add_child(umland)


## Kachelbares Rauschen für den Boden (einmal erzeugt, 256×256).
func _rauschtextur() -> Texture2D:
	var n := FastNoiseLite.new()
	n.seed = 4711
	n.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	n.frequency = 0.012
	n.fractal_octaves = 3
	var bild := n.get_seamless_image(256, 256, false, false, 0.1, true)
	bild.convert(Image.FORMAT_L8)
	bild.generate_mipmaps()
	return ImageTexture.create_from_image(bild)


func _multimesh(m: Mesh, transforms: Array[Transform3D], schatten := true) -> MultiMeshInstance3D:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = m
	mm.instance_count = transforms.size()
	for i in transforms.size():
		mm.set_instance_transform(i, transforms[i])
	var inst := MultiMeshInstance3D.new()
	inst.multimesh = mm
	if not schatten:
		inst.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(inst)
	return inst


func _streu(x: int, y: int, wackeln := 0.3) -> Vector3:
	return welt(x + 0.5 + _zufall.randf_range(-wackeln, wackeln), y + 0.5 + _zufall.randf_range(-wackeln, wackeln))


func _t(ort: Vector3, faktor: float, drehung := -1.0) -> Transform3D:
	var winkel := drehung if drehung >= 0.0 else _zufall.randf_range(0, TAU)
	return Transform3D(Basis(Vector3.UP, winkel).scaled(Vector3.ONE * faktor), ort)


# --- Wasser und Brücken ----------------------------------------------------------------------
func _wasser_und_bruecken() -> void:
	# Flussmaske je Feld (Brücken mit Wasser darunter), weich hochgerechnet → runde Ufer im Shader
	var maske := Image.create(breite, hoehe, false, Image.FORMAT_L8)
	for y in hoehe:
		for x in breite:
			var z := zeichen(x, y)
			maske.set_pixel(x, y, Color.WHITE if z == "~" or z == "=" else Color.BLACK)
			if z == "=":
				_bruecke(x, y)
	maske.resize(breite * 8, hoehe * 8, Image.INTERPOLATE_CUBIC)
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://welt/wasser.gdshader")
	mat.set_shader_parameter("maske", ImageTexture.create_from_image(maske))
	var flaeche := PlaneMesh.new()
	flaeche.size = Vector2(breite * FELD, hoehe * FELD)
	var wasser := MeshInstance3D.new()
	wasser.mesh = flaeche
	wasser.material_override = mat
	wasser.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	wasser.position = Vector3(breite * FELD / 2.0, 0.06, hoehe * FELD / 2.0)
	add_child(wasser)


func _bruecke(x: int, y: int) -> void:
	# Richtung: verbindet Weg/Brücke links-rechts oder oben-unten
	var quer := zeichen(x - 1, y) in [":", "=", "."] or zeichen(x + 1, y) in [":", "=", "."]
	var b := Node3D.new()
	b.position = welt(x + 0.5, y + 0.5)
	b.rotation.y = 0.0 if quer else PI / 2
	add_child(b)
	var holz := Modelle.farbe(Color(0.5, 0.35, 0.21), 0.95, "holz", 1.0)
	var dunkel := Modelle.farbe(Color(0.36, 0.24, 0.15), 0.95, "holz", 1.0)
	var deck := MeshInstance3D.new()
	var box := BoxMesh.new()
	box.size = Vector3(FELD * 1.05, 0.2, FELD * 0.75)
	deck.mesh = box
	deck.material_override = holz
	deck.position.y = 0.32
	b.add_child(deck)
	for seite in [-1, 1]:
		var gelaender := MeshInstance3D.new()
		var stange := BoxMesh.new()
		stange.size = Vector3(FELD * 1.05, 0.08, 0.08)
		gelaender.mesh = stange
		gelaender.material_override = dunkel
		gelaender.position = Vector3(0, 1.1, seite * FELD * 0.36)
		b.add_child(gelaender)
		for px in [-0.5, 0.0, 0.5]:
			var pfosten := MeshInstance3D.new()
			var p := BoxMesh.new()
			p.size = Vector3(0.1, 0.85, 0.1)
			pfosten.mesh = p
			pfosten.material_override = dunkel
			pfosten.position = Vector3(px * FELD, 0.7, seite * FELD * 0.36)
			b.add_child(pfosten)


# --- Wald, Fels, Wiese -----------------------------------------------------------------------
func _wald() -> void:
	var arten := ["laubbaum_a_fern", "laubbaum_b_fern", "laubbaum_c_fern", "laubbaum_klein_fern",
		"tanne_a_fern", "tanne_b_fern"]
	var listen := {}
	for a in arten:
		listen[a] = [] as Array[Transform3D]
	for y in hoehe:
		for x in breite:
			if zeichen(x, y) != "T" or _zufall.randf() > 0.85:
				continue
			var a: String
			if _zufall.randf() < 0.35:
				a = arten[4 + _zufall.randi() % 2]
			else:
				a = arten[_zufall.randi() % 4]
			# Farben der Bäume sind auf die Sonnenrichtung gemalt → nur wenig drehen
			var t := _t(_streu(x, y), _zufall.randf_range(0.5, 0.75), fposmod(_zufall.randf_range(-0.35, 0.35), TAU))
			listen[a].append(t)
	for a in arten:
		_deko(Modelle.mesh(Modelle.NATUR + a + ".glb"), listen[a])


func _fels() -> void:
	var gross := ["stone_largeA", "stone_largeB", "stone_largeC", "stone_largeD", "stone_largeE"]
	var hoch := ["stone_tallA", "stone_tallB", "stone_tallC", "stone_tallD", "stone_tallE"]
	var listen := {}
	for y in hoehe:
		for x in breite:
			if zeichen(x, y) != "^":
				continue
			var name: String = (hoch if _zufall.randf() < 0.3 else gross)[_zufall.randi() % 5]
			if not listen.has(name):
				listen[name] = [] as Array[Transform3D]
			listen[name].append(_t(_streu(x, y, 0.2), Modelle.K * _zufall.randf_range(0.8, 1.1)))
	for name in listen:
		_deko(Modelle.mesh(Modelle.KENNEY + name + ".glb"), listen[name])


func _wiese() -> void:
	# Wie im Zielbild: Wiese mit Blumeninseln, Buschgruppen und einzelnen Bäumen. Wo sie dicht
	# stehen, bestimmt großes Rauschen (Gruppen statt gleichmäßiger Streuung). Alles, was hier
	# steht, räumt _freiraeumen() weg, sobald dort ein Gebäude entsteht.
	var gras := ["grass", "grass_large", "grass_leafs", "grass_leafsLarge"]
	var blumen := ["flower_redA", "flower_purpleA", "flower_yellowA", "flower_redB", "flower_purpleB",
		"flower_yellowB", "flower_redC", "flower_yellowC"]
	var gruppen := FastNoiseLite.new()
	gruppen.seed = 815
	gruppen.frequency = 0.11
	var bluete := FastNoiseLite.new()
	bluete.seed = 4242
	bluete.frequency = 0.16
	var listen := {}
	var buesche := {"busch_a_fern": [] as Array[Transform3D], "busch_b_fern": [] as Array[Transform3D]}
	var baeume := {"laubbaum_a_fern": [] as Array[Transform3D], "laubbaum_b_fern": [] as Array[Transform3D],
		"laubbaum_c_fern": [] as Array[Transform3D], "laubbaum_klein_fern": [] as Array[Transform3D]}
	for y in hoehe:
		for x in breite:
			if zeichen(x, y) != ".":
				continue
			var frei := _rundum_wiese(x, y)  # kein Weg, Acker, Wasser oder Platz daneben
			for i in 2:
				# einzelne Büschel nur ohne das dichte Gras (welt/gras.gd)
				if _zufall.randf() < 0.3 and gras_dichte <= 0.0:
					var n: String = gras[_zufall.randi() % gras.size()]
					_dazu(listen, n, _t(_streu(x, y, 0.48), Modelle.K * _zufall.randf_range(0.5, 0.8)))
			# Blumen: wenige überall, dicht in Inseln
			var b_dichte := smoothstep(0.25, 0.6, bluete.get_noise_2d(x, y))
			var anzahl := 0
			if _zufall.randf() < 0.05:
				anzahl = 1
			if b_dichte > 0.0:
				anzahl += int(round(b_dichte * _zufall.randf_range(2.0, 6.0)))
			var farbe: String = blumen[_zufall.randi() % blumen.size()] if b_dichte > 0.0 else ""
			for i in anzahl:
				var b: String = farbe if farbe != "" and _zufall.randf() < 0.7 else blumen[_zufall.randi() % blumen.size()]
				_dazu(listen, b, _t(_streu(x, y, 0.48), Modelle.K * _zufall.randf_range(0.7, 1.0)))
			# Büsche: am Waldrand und in Gruppen auf der Wiese
			var g := gruppen.get_noise_2d(x, y)
			var am_wald := zeichen(x - 1, y) == "T" or zeichen(x + 1, y) == "T" or zeichen(x, y - 1) == "T" or zeichen(x, y + 1) == "T"
			var p_busch := 0.25 if am_wald else smoothstep(0.2, 0.55, g) * 0.35
			if frei and _zufall.randf() < p_busch:
				var art := "busch_a_fern" if _zufall.randf() < 0.55 else "busch_b_fern"
				buesche[art].append(_t(_streu(x, y, 0.35), _zufall.randf_range(0.7, 1.25), fposmod(_zufall.randf_range(-0.35, 0.35), TAU)))
			# einzelne Bäume, wo Buschgruppen dicht sind
			if frei and not am_wald and g > 0.45 and _zufall.randf() < 0.12:
				var arten: Array = baeume.keys()
				var a: String = arten[_zufall.randi() % arten.size()]
				baeume[a].append(_t(_streu(x, y, 0.25), _zufall.randf_range(0.5, 0.7), fposmod(_zufall.randf_range(-0.35, 0.35), TAU)))
	for n in listen:
		_deko(Modelle.mesh(Modelle.KENNEY + n + ".glb"), listen[n], false)
	for a in buesche:
		_deko(Modelle.mesh(Modelle.NATUR + a + ".glb"), buesche[a])
	for a in baeume:
		_deko(Modelle.mesh(Modelle.NATUR + a + ".glb"), baeume[a])


func _dazu(listen: Dictionary, name: String, t: Transform3D) -> void:
	if not listen.has(name):
		listen[name] = [] as Array[Transform3D]
	listen[name].append(t)


## Liegt ringsum (8 Nachbarn) nur Wiese oder Wald? Dann darf dort ein Busch oder Baum stehen.
func _rundum_wiese(x: int, y: int) -> bool:
	for dy in [-1, 0, 1]:
		for dx in [-1, 0, 1]:
			if not zeichen(x + dx, y + dy) in [".", "T", ""]:
				return false
	return true


## Pflanzen, die einem Gebäude oder Ort weichen müssen (_freiraeumen).
var _dekos: Array[Dictionary] = []  # {"mm": MultiMesh, "basis": Array[Transform3D]}


func _deko(m: Mesh, transforms: Array[Transform3D], schatten := true) -> void:
	if transforms.is_empty():
		return
	var inst := _multimesh(m, transforms, schatten)
	_dekos.append({"mm": inst.multimesh, "basis": transforms})


## Alles Grün in einem Rechteck (Meter, x/z) verschwinden lassen – für Gebäude und Orte.
func _freiraeumen(r: Rect2) -> void:
	if _gras:
		_gras.freiraeumen(r)
	var weg := Transform3D(Basis().scaled(Vector3.ONE * 0.0001), Vector3(0, -10, 0))
	for d in _dekos:
		var basis: Array = d["basis"]
		for i in basis.size():
			var o: Vector3 = basis[i].origin
			if r.has_point(Vector2(o.x, o.z)):
				(d["mm"] as MultiMesh).set_instance_transform(i, weg)


# --- Felder ----------------------------------------------------------------------------------
func _felder(liste: Array) -> void:
	var feldorte: Array = liste.filter(func(o): return o["art"] == "feld")
	if feldorte.is_empty():
		return
	# Die Karte nennt die Zellen je Feld (`orte[].flaeche.zellen`) – sonst wie früher:
	# jede Feldzelle gehört zum nächstgelegenen Feld-Ort.
	for o in feldorte:
		var flaeche = o.get("flaeche")
		if typeof(flaeche) != TYPE_DICTIONARY or not flaeche.has("zellen"):
			continue
		var zellen: Array[Vector2i] = []
		for z in flaeche["zellen"]:
			zellen.append(Vector2i(int(z[0]), int(z[1])))
		_feld_zellen[int(o["id"])] = zellen
	for y in hoehe:
		if not _feld_zellen.is_empty():
			break  # Zellen kamen von der Karte
		for x in breite:
			if zeichen(x, y) != "\"":
				continue
			var bester = feldorte[0]
			for o in feldorte:
				if Vector2(o["x"] - x, o["y"] - y).length() < Vector2(bester["x"] - x, bester["y"] - y).length():
					bester = o
			var id := int(bester["id"])
			if not _feld_zellen.has(id):
				_feld_zellen[id] = [] as Array[Vector2i]
			_feld_zellen[id].append(Vector2i(x, y))
	_zaeune()
	var aehre := Modelle.mesh(Modelle.KENNEY + "crops_wheatStageB.glb")
	for id in _feld_zellen:
		var basis: Array[Transform3D] = []
		for zelle in _feld_zellen[id]:
			for dx in [0.25, 0.75]:
				for dy in [0.25, 0.75]:
					var ort := welt(zelle.x + dx, zelle.y + dy)
					basis.append(_t(ort, Modelle.K * 0.75, 0.0))
		var inst := _multimesh(aehre, basis, false)
		_saat[id] = {"mm": inst.multimesh, "basis": basis}
		inst.multimesh.visible_instance_count = 0


## Zellen eines Feldes (Kartenfelder) – für die Verteilung der Arbeitenden (bewohner.gd).
func feldzellen(id: int) -> Array:
	return _feld_zellen.get(id, [])


## Holzzaun um jedes Feld (wie im Zielbild), mit einer Lücke als Tor zur Seite des Dorfplatzes.
func _zaeune() -> void:
	var latten: Array[Transform3D] = []
	var pfosten: Array[Transform3D] = []
	var richtungen := [Vector2i(0, -1), Vector2i(1, 0), Vector2i(0, 1), Vector2i(-1, 0)]
	for id in _feld_zellen:
		var zellen := {}
		for z in _feld_zellen[id]:
			zellen[z] = true
		var kanten: Array[Array] = []  # [Mitte der Kante (Feldkoordinaten), quer (x-Richtung)?]
		for z in _feld_zellen[id]:
			for r in richtungen:
				if zellen.has(z + r):
					continue
				var mitte := Vector2(z.x + 0.5 + r.x * 0.5, z.y + 0.5 + r.y * 0.5)
				kanten.append([mitte, r.y != 0])
		if kanten.is_empty():
			continue
		# Tor: die Kante, die dem Dorfplatz am nächsten ist, bleibt offen
		var tor := 0
		var platz := Vector2(_platz.x, _platz.z) / FELD
		for i in kanten.size():
			if (kanten[i][0] as Vector2).distance_to(platz) < (kanten[tor][0] as Vector2).distance_to(platz):
				tor = i
		for i in kanten.size():
			var m: Vector2 = kanten[i][0]
			var quer: bool = kanten[i][1]
			var ort := welt(m.x, m.y)
			var dreh := 0.0 if quer else PI / 2
			var wackeln := _zufall.randf_range(-0.03, 0.03)
			if i != tor:
				# fence_simple liegt im Modell bei z ≈ −0,47 (Kachelrand) → auf die Kante schieben
				var dbasis := Basis(Vector3.UP, dreh + wackeln)
				latten.append(Transform3D(dbasis * Basis().scaled(Vector3(FELD, Modelle.K * 0.85, Modelle.K)), ort + dbasis * Vector3(0, 0, 0.465 * Modelle.K)))
			# Pfosten an beiden Enden der Kante (doppelte stören nicht)
			var halb := Vector3(FELD * 0.5, 0, 0) if quer else Vector3(0, 0, FELD * 0.5)
			for s in [-1, 1]:
				pfosten.append(Transform3D(Basis(Vector3.UP, _zufall.randf() * TAU), ort + halb * s))
	_multimesh(Modelle.mesh(Modelle.KENNEY + "fence_simple.glb"), latten)
	var pfahl := CylinderMesh.new()
	pfahl.top_radius = 0.07
	pfahl.bottom_radius = 0.09
	pfahl.height = 1.25
	pfahl.radial_segments = 6
	pfahl.rings = 1
	pfahl.material = Modelle.farbe(Color(0.4, 0.27, 0.16), 0.95, "rinde", 1.4)
	var gesetzt: Array[Transform3D] = []
	for t in pfosten:
		gesetzt.append(t.translated(Vector3(0, 0.62, 0)))
	_multimesh(pfahl, gesetzt)


## Wuchs je Feld: `felder` aus dem Takt ({"<id>": {"aussaat", "ertrag"}}).
func felder_aktualisieren(felder: Dictionary, jahreszeit: String) -> void:
	for schluessel in felder:
		var id := int(schluessel)
		if not _saat.has(id):
			continue
		var f: Dictionary = felder[schluessel]
		var aussaat := float(f.get("aussaat", 0.0)) / 100.0
		var ertrag := float(f.get("ertrag", 0.0))
		var mm: MultiMesh = _saat[id]["mm"]
		var basis: Array = _saat[id]["basis"]
		if aussaat <= 0.0 and ertrag <= 0.0:
			mm.visible_instance_count = 0
			continue
		# gesät: kleine Halme; mit wachsendem Ertrag höher (voll ≈ 3500 Portionen)
		var wuchs := clampf(0.12 + 0.88 * ertrag / 3500.0, 0.12, 1.0)
		var anzahl := int(round(basis.size() * clampf(max(aussaat, 0.3), 0.0, 1.0)))
		mm.visible_instance_count = anzahl
		for i in anzahl:
			var t: Transform3D = basis[i]
			mm.set_instance_transform(i, Transform3D(t.basis.scaled(Vector3(1, wuchs, 1)), t.origin))


# --- Orte ------------------------------------------------------------------------------------
func _orte(liste: Array) -> void:
	# Mitte des Dorfplatzes: Gebäude schauen dorthin
	var platz := Vector3.ZERO
	var n := 0
	for y in hoehe:
		for x in breite:
			if zeichen(x, y) == "#":
				platz += welt(x + 0.5, y + 0.5)
				n += 1
	if n > 0:
		platz /= n
	_platz = platz
	for o in liste:
		if _ist_gebaeude(o):
			_gebaeude(o)
			continue
		var ort := welt(float(o["x"]) + 0.5, float(o["y"]) + 0.5)
		orte[int(o["id"])] = {"art": o["art"], "name": o["name"], "pos": ort}
		if o["art"] != "feld":
			# Arbeitsplätze im Wald oder Fels: genug Lichtung, dass man die Arbeitenden sieht
			var rand: float = FELD * {"lager": 3.0, "holzplatz": 3.2, "steinbruch": 2.6}.get(String(o["art"]), 1.6)
			_freiraeumen(Rect2(ort.x - rand, ort.z - rand, rand * 2.0, rand * 2.0))
		var knoten := Node3D.new()
		knoten.position = ort
		var zum_platz := platz - ort
		if zum_platz.length() > 0.5:
			knoten.rotation.y = atan2(zum_platz.x, zum_platz.z)
		add_child(knoten)
		match String(o["art"]):
			"brunnen":
				_brunnen(knoten)
			"lager":
				_lager(knoten)
			"schlafplatz":
				_lagerfeuer(knoten)
			"holzplatz":
				_holzplatz(knoten)
			"steinbruch":
				_steinbruch(knoten)
			"feld":
				pass
			_:
				knoten.add_child(Modelle.knoten(Modelle.KENNEY + "sign.glb", Modelle.K))
		_schild(ort, String(o["name"]), {"lager": 7.5, "brunnen": 3.9, "schlafplatz": 2.6}.get(String(o["art"]), 2.8))


# --- Gebäude (Phase 7) --------------------------------------------------------------------------
## docs/schnittstelle.md: Ort mit `flaeche` {x, y, breite, hoehe}, `tuer`, `fortschritt`, `besitzer`,
## `verschlossen`; `x`/`y` des Ortes ist die Zelle vor der Tür. Im Takt kommen unter `bauten` immer
## alle Gebäude vollständig (dazu `vorrat` bei Scheunen).
const SCHEUNE_HOLZ := [1.0, 40.0, 120.0, 300.0]  # Stapel neben einer Scheune ab so viel Vorrat
const SCHEUNE_STEIN := [1.0, 20.0, 60.0, 150.0]
const SCHEUNE_NAHRUNG := [1.0, 30.0, 100.0, 250.0, 500.0, 900.0]
var _bauinfo := {}  # Ort-id → {"schild", "name", "form", "vorrat": {ware: Array[Node3D]}}


func _ist_gebaeude(o: Dictionary) -> bool:
	var art := String(o.get("art", ""))
	if art in ["feld", "brunnen", "lager", "schlafplatz", "holzplatz", "steinbruch"]:
		return false
	return typeof(o.get("flaeche")) == TYPE_DICTIONARY or Gebaeude.ARTEN.has(art)


## Was das Aussehen bestimmt – ändert es sich, wird das Gebäude neu aufgestellt.
static func _form(o: Dictionary) -> String:
	return "%s|%s|%s" % [o.get("art", ""), JSON.stringify(o.get("flaeche")), o.get("tuer")]


func _gebaeude(o: Dictionary) -> void:
	var id := int(o["id"])
	var f = o.get("flaeche")
	var x0 := float(o.get("x", 0))
	var y0 := float(o.get("y", 0))
	var b := 1
	var t := 1
	if typeof(f) == TYPE_DICTIONARY:
		x0 = float(f.get("x", x0))
		y0 = float(f.get("y", y0))
		b = maxi(1, int(f.get("breite", 1)))
		t = maxi(1, int(f.get("hoehe", 1)))
	var mitte := welt(x0 + b / 2.0, y0 + t / 2.0)
	_freiraeumen(Rect2(x0 * FELD, y0 * FELD, b * FELD, t * FELD).grow(FELD * 0.6))
	var g := Gebaeude.new()
	g.art = String(o.get("art", "haus"))
	g.breite = b
	g.tiefe_felder = t
	g.muster = id
	g.tuer = String(o.get("tuer", "")) if o.get("tuer") != null else ""
	if not g.tuer in ["n", "o", "s", "w"]:
		g.tuer = _tuer_zum_platz(mitte)  # ohne Angabe: Tür zum Dorfplatz
	g.fortschritt = float(o.get("fortschritt", 1.0)) if o.get("fortschritt") != null else 1.0
	g.position = mitte
	add_child(g)
	g.aufbauen()
	gebaeude[id] = g
	var name := String(o.get("name", g.art))
	orte[id] = {"art": g.art, "name": name, "pos": mitte, "gebaeude": true}
	var info := {"name": name, "form": _form(o), "vorrat": {},
		"rechteck": Rect2(x0 * FELD, y0 * FELD, b * FELD, t * FELD),
		"schild": _schild(mitte, name, 7.5 if Gebaeude.ARTEN.get(g.art, "haus") != "unterstand" else 5.5)}
	if Gebaeude.ARTEN.get(g.art, "") == "scheune":
		info["vorrat"] = _scheunenvorrat(g)
	_bauinfo[id] = info
	_bau_stand(id, o)


func _abreissen(id: int) -> void:
	if gebaeude.has(id):
		gebaeude[id].queue_free()
		gebaeude.erase(id)
	if _bauinfo.has(id):
		var l: Label3D = _bauinfo[id]["schild"]
		_schilder.erase(l)
		l.queue_free()
		_bauinfo.erase(id)
	orte.erase(id)


## Was sich jeden Takt ändern kann: Fortschritt, Schild (Name, Stand, verschlossen), Vorrat.
func _bau_stand(id: int, d: Dictionary) -> void:
	var g: Gebaeude = gebaeude[id]
	var info: Dictionary = _bauinfo[id]
	if d.get("fortschritt") != null:
		g.setze_fortschritt(float(d["fortschritt"]))
	if d.get("name") != null:
		info["name"] = String(d["name"])
		orte[id]["name"] = info["name"]
	var text: String = info["name"]
	if g.fortschritt < 1.0:
		text += " · im Bau %d %%" % int(g.fortschritt * 100.0)
	elif d.get("verschlossen", false):
		text += " · verschlossen"
	(info["schild"] as Label3D).text = text
	var vorrat = d.get("vorrat", {})
	if typeof(vorrat) != TYPE_DICTIONARY or g.fortschritt < 1.0:
		vorrat = {}
	for ware in info["vorrat"]:
		var schwellen: Array = {"holz": SCHEUNE_HOLZ, "stein": SCHEUNE_STEIN, "nahrung": SCHEUNE_NAHRUNG}[ware]
		var menge := float(vorrat.get(ware, 0.0))
		var stapel: Array = info["vorrat"][ware]
		for i in stapel.size():
			stapel[i].visible = menge >= schwellen[i]


## Vorrat einer Scheune sichtbar: links Holz, rechts Steine, vorne links Säcke mit Nahrung.
func _scheunenvorrat(g: Gebaeude) -> Dictionary:
	var teile := Gebaeude.teile()
	var holz: Array[Node3D] = []
	var stein: Array[Node3D] = []
	var nahrung: Array[Node3D] = []
	var aussen := g.halbe_breite + 1.0
	for i in SCHEUNE_HOLZ.size():
		var mi := MeshInstance3D.new()
		mi.mesh = teile["balken_stapel"]
		mi.position = Vector3(-aussen - (i / 2) * 1.3, 0, g.halbe_tiefe - 1.0 - (i % 2) * 2.4)
		mi.rotation.y = PI / 2 + _zufall.randf_range(-0.12, 0.12)
		holz.append(mi)
	for i in SCHEUNE_STEIN.size():
		var mi := MeshInstance3D.new()
		mi.mesh = teile["stein_haufen"]
		mi.position = Vector3(aussen + (i / 2) * 1.4, 0, g.halbe_tiefe - 1.0 - (i % 2) * 2.2)
		mi.rotation.y = _zufall.randf() * TAU
		stein.append(mi)
	var sackleinen := Modelle.farbe(Color(0.78, 0.68, 0.48), 0.95, "leinen", 0.65)  # grobes Leinen
	var kugel := SphereMesh.new()
	kugel.radius = 0.32
	kugel.height = 0.7
	for i in SCHEUNE_NAHRUNG.size():
		var mi := MeshInstance3D.new()
		mi.mesh = kugel
		mi.material_override = sackleinen
		# links vor der Vorderwand (das Tor liegt in der Mitte oder rechts davon)
		mi.position = Vector3(-1.8 - (i % 3) * 0.65, 0.3, g.halbe_tiefe + 0.45 + (i / 3) * 0.6)
		mi.scale = Vector3(1.0, 0.9, 0.85)
		nahrung.append(mi)
	for k in holz + stein + nahrung:
		k.visible = false
		g.add_child(k)
	return {"holz": holz, "stein": stein, "nahrung": nahrung}


func _tuer_zum_platz(ort: Vector3) -> String:
	var d := _platz - ort
	if absf(d.x) > absf(d.z):
		return "o" if d.x > 0 else "w"
	return "s" if d.z > 0 else "n"


## Aus dem Takt: `bauten` = {"<id>": {art, name, flaeche, tuer, fortschritt, besitzer, verschlossen,
## vorrat}}. Neue IDs entstehen ohne neues Laden der Karte; ältere Server schicken evtl. nur
## {"fortschritt": …} für Gebäude, die schon da sind.
func gebaeude_aktualisieren(bauten: Dictionary) -> void:
	for schluessel in bauten:
		var id := int(schluessel)
		var d = bauten[schluessel]
		if typeof(d) != TYPE_DICTIONARY:
			continue
		if gebaeude.has(id) and d.has("art") and _form(d) != _bauinfo[id]["form"]:
			_abreissen(id)  # umgebaut (andere Art, Fläche oder Tür)
		if not gebaeude.has(id):
			if d.has("art"):
				var o: Dictionary = d.duplicate()
				o["id"] = id
				_gebaeude(o)
			continue
		_bau_stand(id, d)


func _schild(ort: Vector3, text: String, hoehe_m: float) -> Label3D:
	var l := Label3D.new()
	l.text = text
	l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	l.font_size = 48
	l.pixel_size = 0.012
	l.outline_size = 14
	l.modulate = Color(1.0, 0.95, 0.82)
	l.outline_modulate = Color(0.2, 0.13, 0.07, 0.85)
	l.position = ort + Vector3(0, hoehe_m, 0)
	l.no_depth_test = false
	add_child(l)
	_schilder.append(l)
	return l


func _process(_delta: float) -> void:
	var kamera := get_viewport().get_camera_3d()
	if kamera == null:
		return
	for l in _schilder:
		var a := smoothstep(SCHILD_WEG, SCHILD_DA, kamera.global_position.distance_to(l.global_position))
		l.visible = a > 0.01
		l.modulate.a = a
		l.outline_modulate.a = 0.85 * a


func _teil(eltern: Node3D, m: Mesh, mat: Material, pos: Vector3, rot := Vector3.ZERO) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = m
	mi.material_override = mat
	mi.position = pos
	mi.rotation = rot
	eltern.add_child(mi)
	return mi


## Mehrere gleiche Teile mit eigener Lage und Farbe in einem Zug (MultiMesh mit Farben), auf Wunsch
## mit Struktur `textur` (Kacheln je Meter, im Weltraum – jedes Teil zeigt einen anderen Ausschnitt).
func _vielfach(eltern: Node3D, m: Mesh, transforms: Array[Transform3D], farben: Array[Color],
		textur := "", kachel := 1.0) -> MultiMeshInstance3D:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	mm.mesh = m
	mm.instance_count = transforms.size()
	for i in transforms.size():
		mm.set_instance_transform(i, transforms[i])
		mm.set_instance_color(i, farben[i])
	var inst := MultiMeshInstance3D.new()
	inst.multimesh = mm
	var mat := StandardMaterial3D.new()
	mat.vertex_color_use_as_albedo = true
	mat.vertex_color_is_srgb = true  # Farben wie überall im Code in sRGB angegeben
	mat.roughness = 0.95
	if textur != "":
		Modelle.strukturieren(mat, textur, kachel)  # Farbe der Teile × Struktur
	inst.material_override = mat
	eltern.add_child(inst)
	return inst


func _steinfarbe() -> Color:
	var grau := _zufall.randf_range(0.42, 0.58)
	return Color(grau + _zufall.randf_range(0.02, 0.07), grau, grau - _zufall.randf_range(0.02, 0.08))


## Brunnen wie im Zielbild: Ring aus versetzt gemauerten Steinen mit Abdeckplatten, zwei Pfosten,
## Seilwinde mit Kurbel, Eimer am Seil, Satteldach aus Holzschindeln.
func _brunnen(k: Node3D) -> void:
	var holz := Modelle.farbe(Color(0.44, 0.29, 0.17), 0.95, "holz", 1.0)
	var holz_dunkel := Modelle.farbe(Color(0.33, 0.21, 0.12), 0.95, "holz", 1.0)
	var eisen := Modelle.farbe(Color(0.32, 0.31, 0.3), 0.5, "eisen", 2.0)
	# Mauerring: drei Lagen, jede um einen halben Stein versetzt
	var r_ring := 1.0
	var anzahl := 14
	var stein := BoxMesh.new()
	stein.size = Vector3(0.44, 0.24, 0.3)
	var lagen: Array[Transform3D] = []
	var farben: Array[Color] = []
	for lage in 3:
		for i in anzahl:
			var w := (i + 0.5 * (lage % 2)) * TAU / anzahl + _zufall.randf_range(-0.03, 0.03)
			var ort := Vector3(sin(w) * r_ring, 0.13 + lage * 0.25, cos(w) * r_ring)
			var basis := Basis(Vector3.UP, w).scaled(Vector3(_zufall.randf_range(0.9, 1.08), _zufall.randf_range(0.9, 1.05), 1.0))
			lagen.append(Transform3D(basis.rotated(Vector3.UP, 0.0), ort))
			farben.append(_steinfarbe())
	# Abdeckplatten oben, etwas breiter
	var platte := BoxMesh.new()
	platte.size = Vector3(0.48, 0.1, 0.42)
	var platten: Array[Transform3D] = []
	var pfarben: Array[Color] = []
	for i in anzahl:
		var w := (i + 0.25) * TAU / anzahl
		platten.append(Transform3D(Basis(Vector3.UP, w + _zufall.randf_range(-0.04, 0.04)), Vector3(sin(w) * r_ring, 0.79, cos(w) * r_ring)))
		var c := _steinfarbe()
		pfarben.append(c.lightened(0.08))
	_vielfach(k, stein, lagen, farben, "stein", 1.6)
	_vielfach(k, platte, platten, pfarben, "stein", 1.6)
	# innen dunkel, unten Wasser
	var innen := CylinderMesh.new()
	innen.top_radius = 0.86
	innen.bottom_radius = 0.86
	innen.height = 0.4
	_teil(k, innen, Modelle.farbe(Color(0.17, 0.16, 0.15)), Vector3(0, 0.2, 0))
	var wasser := CylinderMesh.new()
	wasser.top_radius = 0.84
	wasser.bottom_radius = 0.84
	wasser.height = 0.02
	_teil(k, wasser, Modelle.farbe(Color(0.09, 0.17, 0.19), 0.1), Vector3(0, 0.42, 0))
	# Pfosten (runde Stämme) und Querbalken unter dem Dach
	for s in [-1, 1]:
		var pfosten := CylinderMesh.new()
		pfosten.top_radius = 0.075
		pfosten.bottom_radius = 0.09
		pfosten.height = 2.1
		_teil(k, pfosten, holz, Vector3(s * 0.92, 1.55, 0))
		var strebe := BoxMesh.new()
		strebe.size = Vector3(0.08, 0.5, 0.08)
		_teil(k, strebe, holz_dunkel, Vector3(s * 0.8, 2.38, 0), Vector3(0, 0, s * 0.6))
	var traeger := BoxMesh.new()
	traeger.size = Vector3(2.3, 0.12, 0.12)
	_teil(k, traeger, holz_dunkel, Vector3(0, 2.6, 0))
	# Seilwinde mit Seil, Kurbel und Eimer
	var welle := CylinderMesh.new()
	welle.top_radius = 0.1
	welle.bottom_radius = 0.1
	welle.height = 1.75
	_teil(k, welle, holz, Vector3(0, 1.65, 0), Vector3(0, 0, PI / 2))
	var wickel := CylinderMesh.new()
	wickel.top_radius = 0.125
	wickel.bottom_radius = 0.125
	wickel.height = 0.4
	var seil_mat := Modelle.farbe(Color(0.72, 0.62, 0.44), 0.95, "seil", 2.5)
	_teil(k, wickel, seil_mat, Vector3(0, 1.65, 0), Vector3(0, 0, PI / 2))
	var arm := BoxMesh.new()
	arm.size = Vector3(0.05, 0.36, 0.05)
	_teil(k, arm, eisen, Vector3(1.04, 1.52, 0), Vector3(0, 0, 0))
	var griff := CylinderMesh.new()
	griff.top_radius = 0.03
	griff.bottom_radius = 0.03
	griff.height = 0.22
	_teil(k, griff, holz_dunkel, Vector3(1.13, 1.36, 0), Vector3(0, 0, PI / 2))
	var seil := CylinderMesh.new()
	seil.top_radius = 0.012
	seil.bottom_radius = 0.012
	seil.height = 0.45
	_teil(k, seil, seil_mat, Vector3(0, 1.32, -0.12))
	var eimer := CylinderMesh.new()
	eimer.top_radius = 0.16
	eimer.bottom_radius = 0.13
	eimer.height = 0.26
	_teil(k, eimer, holz, Vector3(0, 0.98, -0.12))
	for y in [0.9, 1.06]:
		var band := CylinderMesh.new()
		band.top_radius = 0.155 if y > 1.0 else 0.142
		band.bottom_radius = band.top_radius
		band.height = 0.03
		_teil(k, band, eisen, Vector3(0, y, -0.12))
	# Satteldach aus Schindeln, First entlang x
	var neigung := deg_to_rad(38.0)
	var schindel := BoxMesh.new()
	schindel.size = Vector3(0.27, 0.035, 0.3)
	var dach: Array[Transform3D] = []
	var dfarben: Array[Color] = []
	var reihen := 5
	var spalten := 9
	for seite in [-1, 1]:
		var b := Basis(Vector3.RIGHT, seite * neigung)
		for r in reihen:
			var d := 0.12 + r * 0.22  # Abstand vom First entlang der Schräge
			for c in spalten + (r % 2):
				var x := (c - (spalten - 1 + (r % 2)) / 2.0) * 0.27
				var ort := Vector3(0, 2.86, 0) + b * Vector3(x, -0.02 * r, seite * d)
				var leicht := Basis(Vector3.UP, _zufall.randf_range(-0.05, 0.05))
				dach.append(Transform3D(b * leicht, ort))
				var braun := _zufall.randf_range(0.0, 0.08)
				dfarben.append(Color(0.48 + braun, 0.33 + braun * 0.7, 0.2 + braun * 0.4))
	_vielfach(k, schindel, dach, dfarben, "holz", 1.8)
	var first := BoxMesh.new()
	first.size = Vector3(2.55, 0.12, 0.16)
	_teil(k, first, holz_dunkel, Vector3(0, 2.92, 0))
	# ein paar flache Steine im Gras rund um den Brunnen
	for i in 5:
		var w := _zufall.randf() * TAU
		var flach := Modelle.knoten(Modelle.KENNEY + ["stone_smallFlatA", "stone_smallFlatB", "stone_smallFlatC"][i % 3] + ".glb", Modelle.K * 0.7)
		flach.position = Vector3(sin(w) * 1.45, 0, cos(w) * 1.45)
		flach.rotation.y = _zufall.randf() * TAU
		k.add_child(flach)


func _lager(k: Node3D) -> void:
	# Scheune aus dem Baukasten; `k` schaut zum Dorfplatz, das Tor („s“ = +z) also auch
	var scheune := Gebaeude.new()
	scheune.art = "scheune"
	scheune.breite = 2
	scheune.tiefe_felder = 2
	scheune.tuer = "s"
	scheune.muster = 7
	k.add_child(scheune)
	scheune.aufbauen()
	# Vorräte daneben: rechts Holzstapel, links Steinhaufen – wie viele, sagt der Takt (`lager`)
	var teile := Gebaeude.teile()
	for i in LAGER_HOLZ.size():
		var stapel := MeshInstance3D.new()
		stapel.mesh = teile["balken_stapel"]
		stapel.position = Vector3(4.3 + (i / 2) * 1.3, 0.0, 1.6 - (i % 2) * 2.6)
		stapel.rotation.y = PI / 2 + _zufall.randf_range(-0.12, 0.12)
		stapel.visible = false
		k.add_child(stapel)
		_lager_holz.append(stapel)
	for i in LAGER_STEIN.size():
		var haufen := MeshInstance3D.new()
		haufen.mesh = teile["stein_haufen"]
		haufen.position = Vector3(-4.4 - (i / 2) * 1.4, 0.0, 1.3 - (i % 2) * 2.4)
		haufen.rotation.y = _zufall.randf() * TAU
		haufen.visible = false
		k.add_child(haufen)
		_lager_stein.append(haufen)


## Lagerbestand aus dem Takt (`lager`): je Schwelle ein Holzstapel bzw. Steinhaufen mehr.
func lager_aktualisieren(lager: Dictionary) -> void:
	var holz := float(lager.get("holz", 0.0))
	var stein := float(lager.get("stein", 0.0))
	for i in _lager_holz.size():
		_lager_holz[i].visible = holz >= LAGER_HOLZ[i] and not _unter_gebaeude(_lager_holz[i])
	for i in _lager_stein.size():
		_lager_stein[i].visible = stein >= LAGER_STEIN[i] and not _unter_gebaeude(_lager_stein[i])


## Steht ein gebautes Gebäude (mit einem halben Feld Rand) dort, wo die Ansicht etwas abstellt?
func _unter_gebaeude(k: Node3D) -> bool:
	var p := k.global_position
	for id in _bauinfo:
		var r: Rect2 = _bauinfo[id]["rechteck"]
		if r.grow(FELD * 0.5).has_point(Vector2(p.x, p.z)):
			return true
	return false


## Nachts Licht in Gebäuden, in denen jemand schläft: {Ort-id: Anzahl}; `nacht` 0…1.
func drinnen_aktualisieren(schlafende: Dictionary, nacht: float) -> void:
	for id in gebaeude:
		gebaeude[id].setze_licht(nacht * minf(1.0, 0.6 + 0.2 * schlafende.get(id, 0)) if schlafende.has(id) else 0.0)


## Lagerfeuer: Steinkreis, Glutbett, Scheite als Zelt, flackernde Flammen (flamme.gdshader),
## Funken und Rauch; ringsum vier Baumstämme zum Sitzen.
func _lagerfeuer(k: Node3D) -> void:
	# Steinkreis
	var steine := ["stone_smallA", "stone_smallB", "stone_smallC", "stone_smallD", "stone_smallE", "stone_smallF"]
	for i in 11:
		var w := i * TAU / 11 + _zufall.randf_range(-0.08, 0.08)
		var st := Modelle.knoten(Modelle.KENNEY + steine[_zufall.randi() % steine.size()] + ".glb", Modelle.K * _zufall.randf_range(0.42, 0.55))
		st.position = Vector3(sin(w) * 0.78, 0, cos(w) * 0.78)
		st.rotation.y = _zufall.randf() * TAU
		k.add_child(st)
	# Glutbett: Asche und glühende Kohlen
	var asche := CylinderMesh.new()
	asche.top_radius = 0.62
	asche.bottom_radius = 0.66
	asche.height = 0.06
	_teil(k, asche, Modelle.farbe(Color(0.16, 0.14, 0.13)), Vector3(0, 0.03, 0))
	var glut := StandardMaterial3D.new()
	glut.albedo_color = Color(0.9, 0.3, 0.08)
	glut.emission_enabled = true
	glut.emission = Color(1.0, 0.35, 0.06)
	glut.emission_energy_multiplier = 2.5
	var kohle := SphereMesh.new()
	kohle.radius = 0.07
	kohle.height = 0.08
	for i in 9:
		var w := _zufall.randf() * TAU
		var r := _zufall.randf_range(0.05, 0.42)
		var mi := _teil(k, kohle, glut, Vector3(sin(w) * r, 0.06, cos(w) * r))
		mi.scale = Vector3.ONE * _zufall.randf_range(0.7, 1.4)
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	# Scheite als Zelt, oben angekohlt
	var rinde := Modelle.farbe(Color(0.36, 0.24, 0.14), 0.95, "rinde", 2.0)
	var kohlschwarz := Modelle.farbe(Color(0.1, 0.08, 0.07))
	for i in 6:
		var w := i * TAU / 6 + 0.3
		var scheit := Node3D.new()
		scheit.position = Vector3(sin(w) * 0.42, 0.06, cos(w) * 0.42)
		scheit.rotation = Vector3(0, w, 0)
		k.add_child(scheit)
		var neigung := Node3D.new()
		neigung.rotation.x = -0.62  # zur Mitte kippen
		scheit.add_child(neigung)
		var unten := CylinderMesh.new()
		unten.top_radius = 0.06
		unten.bottom_radius = 0.07
		unten.height = 0.62
		_teil(neigung, unten, rinde, Vector3(0, 0.31, 0))
		var oben := CylinderMesh.new()
		oben.top_radius = 0.045
		oben.bottom_radius = 0.06
		oben.height = 0.26
		_teil(neigung, oben, kohlschwarz, Vector3(0, 0.74, 0))
	# Flammen: mehrere Zungen, jede flackert für sich
	var flamme := Node3D.new()
	k.add_child(flamme)
	var zungen := [[0.36, 1.25, Vector3(0, 0, 0), 0.0, 1.8], [0.24, 1.0, Vector3(0.14, 0, 0.06), 1.7, 1.6],
		[0.22, 0.9, Vector3(-0.12, 0, -0.09), 3.1, 1.6], [0.2, 0.75, Vector3(-0.04, 0, 0.14), 5.3, 1.5],
		[0.14, 0.7, Vector3(0.02, 0, 0.02), 4.4, 2.6]]
	for z in zungen:
		var kegel := CylinderMesh.new()
		kegel.top_radius = 0.0
		kegel.bottom_radius = z[0]
		kegel.height = z[1]
		kegel.radial_segments = 12
		kegel.rings = 6
		var mat := ShaderMaterial.new()
		mat.shader = preload("res://welt/flamme.gdshader")
		mat.set_shader_parameter("phase", z[3])
		mat.set_shader_parameter("hoehe", z[1])
		mat.set_shader_parameter("staerke", z[4])
		if z[0] < 0.15:  # innerer Kern heller
			mat.set_shader_parameter("unten", Color(1.0, 0.65, 0.2))
			mat.set_shader_parameter("oben", Color(1.0, 0.95, 0.7))
		var mi := MeshInstance3D.new()
		mi.mesh = kegel
		mi.material_override = mat
		mi.position = z[2] + Vector3(0, 0.12 + z[1] / 2.0, 0)
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		flamme.add_child(mi)
	k.add_child(_funken())
	k.add_child(_rauch())
	var licht := OmniLight3D.new()
	licht.light_color = Color(1.0, 0.6, 0.3)
	licht.omni_range = 14.0
	licht.light_energy = 0.0
	licht.shadow_enabled = true
	licht.position.y = 1.2
	k.add_child(licht)
	feuer.append({"licht": licht, "flamme": flamme})
	# Sitzstämme im Kreis
	for i in 4:
		var w := i * TAU / 4 + 0.4
		_sitzstamm(k, Vector3(cos(w) * 2.6, 0, sin(w) * 2.6), -w + PI / 2, _zufall.randf_range(1.4, 1.8))


const RINDE := preload("res://welt/rinde.gdshader")


## Ein liegender Baumstamm zum Sitzen: Rinde, helle Schnittflächen mit Jahresring, ein Aststumpf.
func _sitzstamm(k: Node3D, ort: Vector3, drehung: float, laenge: float) -> void:
	var stamm := Node3D.new()
	stamm.position = ort
	stamm.rotation.y = drehung + _zufall.randf_range(-0.12, 0.12)
	k.add_child(stamm)
	var r := _zufall.randf_range(0.2, 0.24)
	var rinde := ShaderMaterial.new()  # Borke mit Furchen und Platten (rinde.gdshader)
	rinde.shader = RINDE
	rinde.set_shader_parameter("farbe", Color(0.36, 0.27, 0.19).darkened(_zufall.randf_range(0.0, 0.15)))
	rinde.set_shader_parameter("saat", _zufall.randf_range(0.0, 50.0))
	var holz := Modelle.farbe(Color(0.82, 0.66, 0.44))
	var ring := Modelle.farbe(Color(0.62, 0.45, 0.28))
	var walze := CylinderMesh.new()
	walze.top_radius = r
	walze.bottom_radius = r * 1.05
	walze.height = laenge
	walze.radial_segments = 20
	walze.rings = 6
	_teil(stamm, walze, rinde, Vector3(0, r * 0.85, 0), Vector3(0, 0, PI / 2))
	for seite in [-1, 1]:
		var schnitt := CylinderMesh.new()
		schnitt.top_radius = r * 0.92
		schnitt.bottom_radius = r * 0.92
		schnitt.height = 0.02
		schnitt.radial_segments = 12
		_teil(stamm, schnitt, holz, Vector3(seite * (laenge / 2.0 + 0.005), r * 0.85, 0), Vector3(0, 0, PI / 2))
		var kern := CylinderMesh.new()
		kern.top_radius = r * 0.45
		kern.bottom_radius = r * 0.45
		kern.height = 0.024
		kern.radial_segments = 10
		_teil(stamm, kern, ring, Vector3(seite * (laenge / 2.0 + 0.006), r * 0.85, 0), Vector3(0, 0, PI / 2))
	var ast := CylinderMesh.new()
	ast.top_radius = 0.04
	ast.bottom_radius = 0.06
	ast.height = 0.2
	_teil(stamm, ast, rinde, Vector3(laenge * 0.25, r * 0.85 + r * 0.7, -r * 0.5), Vector3(-0.7, 0, 0.3))


func _funken() -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.amount = 14
	p.lifetime = 1.8
	p.position.y = 0.5
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = 0.2
	p.direction = Vector3.UP
	p.spread = 25.0
	p.initial_velocity_min = 0.8
	p.initial_velocity_max = 1.8
	p.gravity = Vector3(0, 0.3, 0)
	p.damping_min = 0.3
	p.damping_max = 0.6
	p.scale_amount_min = 0.5
	p.scale_amount_max = 1.0
	var kurve := Curve.new()
	kurve.add_point(Vector2(0, 1))
	kurve.add_point(Vector2(1, 0))
	p.scale_amount_curve = kurve
	var funke := SphereMesh.new()
	funke.radius = 0.025
	funke.height = 0.05
	funke.radial_segments = 4
	funke.rings = 2
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = Color(1.0, 0.7, 0.3)
	mat.emission_enabled = true
	mat.emission = Color(1.0, 0.55, 0.15)
	mat.emission_energy_multiplier = 4.0
	funke.material = mat
	p.mesh = funke
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return p


func _rauch() -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.amount = 12
	p.lifetime = 5.0
	p.position.y = 1.1
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = 0.15
	p.direction = Vector3(0.15, 1, 0.05)
	p.spread = 12.0
	p.initial_velocity_min = 0.35
	p.initial_velocity_max = 0.55
	p.gravity = Vector3(0.12, 0.05, 0.04)  # leichter Wind
	p.scale_amount_min = 0.8
	p.scale_amount_max = 1.2
	var kurve := Curve.new()
	kurve.add_point(Vector2(0, 0.4))
	kurve.add_point(Vector2(1, 1.0))
	p.scale_amount_curve = kurve
	var farbe := Gradient.new()
	farbe.set_color(0, Color(0.55, 0.52, 0.5, 0.0))
	farbe.add_point(0.15, Color(0.55, 0.52, 0.5, 0.35))
	farbe.set_color(farbe.get_point_count() - 1, Color(0.7, 0.68, 0.66, 0.0))
	p.color_ramp = farbe
	var quad := QuadMesh.new()
	quad.size = Vector2(0.9, 0.9)
	var mat := StandardMaterial3D.new()
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	mat.vertex_color_use_as_albedo = true
	mat.albedo_texture = _rauchtextur()
	mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	quad.material = mat
	p.mesh = quad
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return p


## Weiche runde Wolke (64×64), einmal erzeugt.
static var _rauch_tex: Texture2D
func _rauchtextur() -> Texture2D:
	if _rauch_tex:
		return _rauch_tex
	var bild := Image.create(64, 64, false, Image.FORMAT_RGBA8)
	var n := FastNoiseLite.new()
	n.frequency = 0.09
	for y in 64:
		for x in 64:
			var d := Vector2(x - 31.5, y - 31.5).length() / 32.0
			var a := clampf(1.0 - d, 0.0, 1.0)
			a = a * a * (0.7 + 0.3 * n.get_noise_2d(x, y))
			bild.set_pixel(x, y, Color(1, 1, 1, clampf(a, 0.0, 1.0)))
	bild.generate_mipmaps()
	_rauch_tex = ImageTexture.create_from_image(bild)
	return _rauch_tex


func _holzplatz(k: Node3D) -> void:
	var stapel := Modelle.knoten(Modelle.KENNEY + "log_stackLarge.glb", Modelle.K * 0.7)
	stapel.position = Vector3(-1.0, 0, -0.8)
	k.add_child(stapel)
	var klotz := Modelle.knoten(Modelle.KENNEY + "stump_roundDetailed.glb", Modelle.K * 0.8)
	klotz.position = Vector3(0.9, 0, 0.6)
	k.add_child(klotz)
	var stamm := Modelle.knoten(Modelle.KENNEY + "log_large.glb", Modelle.K * 0.8)
	stamm.position = Vector3(1.2, 0, -1.4)
	stamm.rotation.y = 0.6
	k.add_child(stamm)


func _steinbruch(k: Node3D) -> void:
	var teile := [["stone_tallB", Vector3(-1.2, 0, -1.0), 1.0], ["stone_largeC", Vector3(1.0, 0, -0.6), 0.9],
		["stone_smallA", Vector3(0.6, 0, 1.0), 1.0], ["stone_smallC", Vector3(1.2, 0, 1.3), 1.0],
		["stone_smallFlatA", Vector3(-0.3, 0, 1.2), 1.0]]
	for t in teile:
		var s := Modelle.knoten(Modelle.KENNEY + t[0] + ".glb", Modelle.K * t[2])
		s.position = t[1]
		s.rotation.y = _zufall.randf_range(0, TAU)
		k.add_child(s)
