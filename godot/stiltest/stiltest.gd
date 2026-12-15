extends Node3D
## Stiltest: die Fachwerkhütte aus Blender im Abendlicht wie im Zielbild.
##
## Bedienung: Maus ziehen = drehen, Mausrad = zoomen, Leertaste = automatisch drehen an/aus.
## Bildschirmfoto ohne Bedienung:
##   Godot --path godot -- --bildschirmfoto=C:/pfad/bild.png [--winkel=35] [--abstand=24] [--mitte=x,z]

var mitte := Vector3(3.25, 2.2, -2.25)  # Blickpunkt: Mitte der Hütte (Blender x, z, -y)

var winkel := deg_to_rad(-40.0)  # Blickrichtung um die Hochachse
var neigung := deg_to_rad(34.0)
var abstand := 24.0
var auto_drehen := false
var kamera: Camera3D
var foto_pfad := ""
var bilder := 0


func _ready() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--bildschirmfoto="):
			foto_pfad = arg.get_slice("=", 1)
		elif arg.begins_with("--winkel="):
			winkel = deg_to_rad(float(arg.get_slice("=", 1)))
		elif arg.begins_with("--abstand="):
			abstand = float(arg.get_slice("=", 1))
		elif arg.begins_with("--mitte="):  # x,z
			var xz := arg.get_slice("=", 1).split(",")
			mitte = Vector3(float(xz[0]), 1.0, float(xz[1]))
	_umgebung()
	_sonne()
	_wiese()
	_natur()
	_figuren()
	kamera = Camera3D.new()
	kamera.fov = 30.0
	add_child(kamera)
	_kamera_setzen()


func _umgebung() -> void:
	var himmel_mat := ProceduralSkyMaterial.new()
	himmel_mat.sky_top_color = Color(0.42, 0.56, 0.74)
	himmel_mat.sky_horizon_color = Color(0.98, 0.78, 0.55)
	himmel_mat.ground_horizon_color = Color(0.85, 0.68, 0.48)
	himmel_mat.ground_bottom_color = Color(0.3, 0.26, 0.2)
	himmel_mat.sun_angle_max = 20.0
	var himmel := Sky.new()
	himmel.sky_material = himmel_mat

	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = himmel
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_energy = 0.9
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.ssao_enabled = true
	env.ssao_radius = 1.2
	env.ssao_intensity = 1.6
	env.glow_enabled = true
	env.glow_intensity = 0.35
	env.glow_bloom = 0.05
	env.fog_enabled = true
	env.fog_light_color = Color(0.95, 0.78, 0.58)
	env.fog_density = 0.004
	env.fog_sun_scatter = 0.25
	env.adjustment_enabled = true
	env.adjustment_saturation = 1.1

	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)


func _sonne() -> void:
	var sonne := DirectionalLight3D.new()
	sonne.light_color = Color(1.0, 0.8, 0.58)
	sonne.light_energy = 1.6
	sonne.shadow_enabled = true
	sonne.directional_shadow_max_distance = 80.0
	sonne.rotation_degrees = Vector3(-30.0, -135.0, 0.0)  # tiefe Abendsonne von links hinten
	add_child(sonne)


func _wiese() -> void:
	var boden := MeshInstance3D.new()
	var ebene := PlaneMesh.new()
	ebene.size = Vector2(80, 80)
	boden.mesh = ebene
	# Wiese mit Farbflecken statt einer Einheitsfläche: Rauschen → Verlauf zwischen Grüntönen
	var verlauf := Gradient.new()
	verlauf.offsets = PackedFloat32Array([0.0, 0.45, 0.7, 1.0])
	verlauf.colors = PackedColorArray([
		Color(0.3, 0.42, 0.14), Color(0.42, 0.54, 0.2), Color(0.52, 0.58, 0.24), Color(0.62, 0.56, 0.28),
	])
	var rauschen := FastNoiseLite.new()
	rauschen.seed = 4711
	rauschen.frequency = 0.012
	rauschen.fractal_octaves = 4
	var textur := NoiseTexture2D.new()
	textur.width = 1024
	textur.height = 1024
	textur.seamless = true
	textur.noise = rauschen
	textur.color_ramp = verlauf
	var mat := StandardMaterial3D.new()
	mat.albedo_texture = textur
	mat.uv1_scale = Vector3(3, 3, 1)
	mat.roughness = 1.0
	boden.material_override = mat
	add_child(boden)
	# ausgetretener Erdweg vom Tor nach vorne und Vorplatz vor der Tür
	var erde := StandardMaterial3D.new()
	erde.albedo_color = Color(0.56, 0.42, 0.27)
	erde.roughness = 1.0
	for teil in [[Vector3(3.25, 0.005, 14.5), Vector2(2.2, 15.0)], [Vector3(3.25, 0.004, 1.2), Vector2(3.0, 1.6)]]:
		var weg := MeshInstance3D.new()
		var flaeche := PlaneMesh.new()
		flaeche.size = teil[1]
		weg.mesh = flaeche
		weg.position = teil[0]
		weg.material_override = erde
		add_child(weg)


# --- Umgebung aus dem Kenney Nature Kit (CC0) -------------------------------------------------
# Hütte: x 0..6.5, z -4.5..0, Tür vorne (+z) bei x ≈ 3.25. Kenney: 1 Einheit = 1 Kachel.
const KENNEY := "res://modelle/kenney_nature-kit/"
const K := 3.2  # Maßstab Kenney → Meter (Zaun ≈ 1,1 m)
const NATUR := "res://modelle/natur/"  # eigene Bäume und Büsche, Maße in Metern

var zufall := RandomNumberGenerator.new()

# Kenney-Farben (kühles Mint/Lachs) → warme Palette des Zielbilds, nach Materialname
const PALETTE := {
	"grass": Color(0.42, 0.56, 0.2), "leafsGreen": Color(0.4, 0.55, 0.19),
	"leafsDark": Color(0.27, 0.4, 0.14), "leafsFall": Color(0.86, 0.56, 0.2),
	"dirt": Color(0.56, 0.41, 0.26), "dirtDark": Color(0.43, 0.31, 0.19),
	"stone": Color(0.63, 0.59, 0.53), "stoneDark": Color(0.49, 0.46, 0.41),
	"woodBark": Color(0.4, 0.27, 0.17), "woodBarkDark": Color(0.3, 0.2, 0.12),
	"wood": Color(0.6, 0.42, 0.25), "woodDark": Color(0.4, 0.27, 0.16),
	"woodInner": Color(0.82, 0.67, 0.46), "colorRed": Color(0.82, 0.26, 0.2),
	"colorRedDark": Color(0.62, 0.17, 0.14), "colorPurple": Color(0.56, 0.4, 0.74),
	"colorYellow": Color(0.96, 0.76, 0.26),
}
var _umgefaerbt := {}


func _umfaerben(knoten: Node) -> void:
	if knoten is MeshInstance3D:
		var mesh: Mesh = knoten.mesh
		for i in mesh.get_surface_count():
			var mat := mesh.surface_get_material(i) as BaseMaterial3D
			if mat == null or not PALETTE.has(mat.resource_name):
				continue
			if not _umgefaerbt.has(mat.resource_name):
				var neu: BaseMaterial3D = mat.duplicate()
				neu.albedo_color = PALETTE[mat.resource_name]
				neu.roughness = 0.95
				_umgefaerbt[mat.resource_name] = neu
			knoten.set_surface_override_material(i, _umgefaerbt[mat.resource_name])
	for kind in knoten.get_children():
		_umfaerben(kind)


func _setze(modell: String, ort: Vector3, drehung := 0.0, faktor := K, versatz := Vector3.ZERO) -> void:
	var halter := Node3D.new()
	halter.position = ort
	halter.rotation.y = deg_to_rad(drehung)
	add_child(halter)
	var pfad := modell if modell.begins_with("res://") else KENNEY + modell + ".glb"
	var teil: Node3D = load(pfad).instantiate()
	teil.scale = Vector3.ONE * faktor
	teil.position = versatz * faktor
	if pfad.begins_with(NATUR):
		_vertexfarben(teil)
	else:
		_umfaerben(teil)
	halter.add_child(teil)


func _vertexfarben(knoten: Node) -> void:
	# Godots glTF-Import setzt „Vertexfarbe als Albedo“ uneinheitlich (mal fehlt es beim Laub, mal
	# steht es bei der Rinde). Eigene Modelle: nur das Material „laub“ nimmt die Vertexfarbe.
	if knoten is MeshInstance3D:
		for i in knoten.mesh.get_surface_count():
			var mat := knoten.mesh.surface_get_material(i) as BaseMaterial3D
			if mat != null:
				mat.vertex_color_use_as_albedo = mat.resource_name == "laub"
	for kind in knoten.get_children():
		_vertexfarben(kind)


func _frei(p: Vector3) -> bool:
	# nicht in der Hütte (mit Rand), nicht auf dem Weg zur Tür
	if p.x > -1.5 and p.x < 8.0 and p.z > -6.0 and p.z < 1.2:
		return false
	if abs(p.x - 3.25) < 1.3 and p.z > 0.0 and p.z < 8.0:
		return false
	return true


func _natur() -> void:
	zufall.seed = 4711
	# Eigene Bäume (blender/natur/baeume.py), vor allem hinter der Hütte, Tannen weiter weg.
	# Nur wenig drehen: Die Blattfarben sind auf die Sonnenrichtung gemalt.
	var baeume := [
		["laubbaum_a", Vector3(-6.5, 0, -7.5)], ["laubbaum_c", Vector3(-2.0, 0, -11.5)],
		["laubbaum_b", Vector3(10.5, 0, -8.5)], ["laubbaum_klein", Vector3(13.0, 0, -2.0)],
		["laubbaum_a", Vector3(-9.5, 0, -1.0)], ["laubbaum_b", Vector3(5.5, 0, -13.0)],
		["tanne_a", Vector3(-13.0, 0, -12.0)], ["tanne_b", Vector3(-8.0, 0, -16.0)],
		["tanne_a", Vector3(2.0, 0, -19.0)], ["tanne_b", Vector3(11.0, 0, -17.0)],
		["tanne_a", Vector3(18.0, 0, -12.0)], ["laubbaum_c", Vector3(16.5, 0, 5.0)],
		["laubbaum_klein", Vector3(-11.5, 0, 6.5)], ["tanne_b", Vector3(-17.0, 0, -3.0)],
	]
	for b in baeume:
		_setze(NATUR + b[0] + ".glb", b[1], zufall.randf_range(-20, 20), zufall.randf_range(0.9, 1.1))
	# Büsche an den Ecken der Hütte und am Zaun
	for ort in [Vector3(-1.2, 0, 0.6), Vector3(7.7, 0, 0.8), Vector3(-1.4, 0, -5.4), Vector3(8.0, 0, -5.6),
			Vector3(-4.0, 0, 6.2), Vector3(10.6, 0, 6.0)]:
		_setze(NATUR + ["busch_a", "busch_b"][zufall.randi() % 2] + ".glb", ort,
			zufall.randf_range(-20, 20), zufall.randf_range(0.9, 1.2))
	# Gartenzaun vor der Hütte, Tor gegenüber der Tür
	var laenge := K  # ein Zaunstück ist eine Kachel lang
	for i in range(5):
		var x := 3.25 + (i - 2) * laenge
		_setze("fence_gate" if i == 2 else "fence_simple", Vector3(x, 0, 7.0), 0, K, Vector3(0, 0, 0.465))
	for seite in [-1, 1]:
		var x: float = 3.25 + seite * 2.5 * laenge
		for j in range(2):
			_setze("fence_simple", Vector3(x, 0, 7.0 - (j + 0.5) * laenge), 90, K, Vector3(0, 0, 0.465))
	# Trittsteine von der Tür zum Tor
	for j in range(3):
		_setze("path_stone", Vector3(3.25, 0.01, 1.4 + j * 1.9), 90 + zufall.randf_range(-8, 8), K * 0.6)
	# Blumen vor der Hauswand und im Garten
	var blumen := ["flower_redA", "flower_redB", "flower_purpleA", "flower_purpleB", "flower_yellowA",
		"flower_yellowB", "flower_redC", "flower_purpleC"]
	for i in range(44):
		var p := Vector3(zufall.randf_range(-0.8, 7.3), 0, zufall.randf_range(1.2, 2.2))
		if i >= 14:
			p = Vector3(zufall.randf_range(-3.5, 10.0), 0, zufall.randf_range(2.5, 6.0))
		if abs(p.x - 3.25) > 1.2:
			_setze(blumen[zufall.randi() % blumen.size()], p, zufall.randf_range(0, 360), K * 0.6)
	# Grasbüschel, Steine
	var gras := ["grass", "grass_large", "grass_leafs", "grass_leafsLarge"]
	for i in range(260):
		var w := zufall.randf_range(0, TAU)
		var r := zufall.randf_range(3.0, 24.0)
		var p := Vector3(3.25 + cos(w) * r, 0, -2.25 + sin(w) * r)
		if _frei(p):
			_setze(gras[zufall.randi() % gras.size()], p, zufall.randf_range(0, 360), K * zufall.randf_range(0.45, 0.75))
	for i in range(10):
		var p := Vector3(zufall.randf_range(-12, 18), 0, zufall.randf_range(-12, 12))
		if _frei(p):
			_setze(["rock_smallA", "rock_smallC", "rock_smallFlatA", "stone_smallB"][i % 4], p,
				zufall.randf_range(0, 360), K)
	# Holzstapel und Hackklotz an der linken Giebelseite
	_setze("log_stackLarge", Vector3(-1.5, 0, -2.4), 0, K * 0.55)
	_setze("stump_roundDetailed", Vector3(-3.0, 0, -0.4), 30, K * 0.7)


# --- Bewohner (blender/figuren/figuren.py, bewegt durch figur.gd) --------------------------------
const FigurSkript := preload("res://gemeinsam/figur.gd")


func _bewohner(modell: String, art: String, ort: Vector3, blick := 0.0, weg: Array[Vector3] = [],
		tempo := 1.3, ausgewaehlt := false) -> void:
	var f: Node3D = FigurSkript.new()
	f.modell = modell
	f.art = art
	f.weg = weg
	f.tempo = tempo
	f.ausgewaehlt = ausgewaehlt
	f.axt = art == "arbeiten"
	f.position = ort
	f.rotation.y = deg_to_rad(blick)
	add_child(f)


func _figuren() -> void:
	# Bäuerin (ausgewählt wie im Zielbild) geht von der Tür durchs Tor auf den Weg und zurück
	_bewohner("baeuerin", "gehen", Vector3.ZERO, 0,
		[Vector3(3.25, 0, 1.0), Vector3(3.25, 0, 7.5), Vector3(3.6, 0, 15.0)], 1.1, true)
	# Bauer läuft draußen am Zaun entlang zum Weg
	_bewohner("bauer", "gehen", Vector3.ZERO, 0,
		[Vector3(15.0, 0, 9.5), Vector3(4.6, 0, 9.0), Vector3(4.2, 0, 18.0)], 1.4)
	# Schmied hackt Holz am Hackklotz
	_bewohner("schmied", "arbeiten", Vector3(-3.0, 0, 0.55), 180)
	# Magd und der Alte reden im Garten
	_bewohner("magd", "reden", Vector3(8.6, 0, 3.2), 20)
	_bewohner("alter", "reden", Vector3(8.2, 0, 4.4), 200)
	# Kind läuft im Garten herum
	_bewohner("kind", "gehen", Vector3.ZERO, 0,
		[Vector3(-1.5, 0, 3.0), Vector3(1.5, 0, 5.8), Vector3(-2.8, 0, 6.0), Vector3(-1.5, 0, 3.0)], 2.2)


func _kamera_setzen() -> void:
	var richtung := Vector3(
		sin(winkel) * cos(neigung), sin(neigung), cos(winkel) * cos(neigung)
	)
	kamera.position = mitte + richtung * abstand
	kamera.look_at(mitte, Vector3.UP)


func _process(delta: float) -> void:
	if auto_drehen:
		winkel += delta * 0.25
		_kamera_setzen()
	if foto_pfad != "":
		bilder += 1
		if bilder == 90:  # Schatten und SSAO einschwingen lassen
			var bild := get_viewport().get_texture().get_image()
			bild.save_png(foto_pfad)
			print("Bildschirmfoto: ", foto_pfad)
			get_tree().quit()


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and event.button_mask & MOUSE_BUTTON_MASK_LEFT:
		winkel -= event.relative.x * 0.006
		neigung = clamp(neigung + event.relative.y * 0.004, deg_to_rad(8.0), deg_to_rad(80.0))
		_kamera_setzen()
	elif event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_WHEEL_UP:
			abstand = max(abstand * 0.9, 6.0)
			_kamera_setzen()
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			abstand = min(abstand * 1.1, 80.0)
			_kamera_setzen()
	elif event is InputEventKey and event.pressed and event.keycode == KEY_SPACE:
		auto_drehen = not auto_drehen
