extends Node3D
## Vorführung des Gebäude-Baukastens (gemeinsam/gebaeude.gd): Arten, Größen, Türseiten, Baustufen.
##
##   Godot --path godot res://baukasten/baukasten.tscn -- [--bildschirmfoto=C:/pfad/bild.png]
##         [--mitte=x,z] [--abstand=60] [--winkel=-30] [--neigung=40]
## Maus: rechte Taste ziehen = drehen, Rad = zoomen.

const FELD := 2.5

var _mitte := Vector3(30, 0, 22)
var _abstand := 70.0
var _winkel := deg_to_rad(-28.0)
var _neigung := deg_to_rad(38.0)
var _kamera: Camera3D
var _foto := ""
var _bilder := 0


func _ready() -> void:
	for arg in OS.get_cmdline_user_args():
		var wert := arg.get_slice("=", 1)
		if arg.begins_with("--bildschirmfoto="):
			_foto = wert
		elif arg.begins_with("--mitte="):
			_mitte = Vector3(float(wert.get_slice(",", 0)), 0, float(wert.get_slice(",", 1)))
		elif arg.begins_with("--abstand="):
			_abstand = float(wert)
		elif arg.begins_with("--winkel="):
			_winkel = deg_to_rad(float(wert))
		elif arg.begins_with("--neigung="):
			_neigung = deg_to_rad(float(wert))
	_umgebung()
	# Reihe 1: Baustufen eines Hauses 2×2
	var stufen := [0.08, 0.3, 0.6, 0.8, 0.9, 1.0]
	for i in stufen.size():
		_gebaeude("haus", 2, 2, "s", stufen[i], Vector2(i * 4, 0), "%d %%" % int(stufen[i] * 100))
	# Reihe 2: Größen
	var groessen := [[1, 1], [2, 1], [3, 2], [4, 3], [6, 2]]
	var x := 0
	for g in groessen:
		_gebaeude("haus", g[0], g[1], "s", 1.0, Vector2(x, 6), "%d×%d" % g)
		x += g[0] + 2
	# Reihe 3: Arten und Türseiten
	_gebaeude("scheune", 3, 2, "s", 1.0, Vector2(0, 12), "Scheune 3×2")
	_gebaeude("unterstand", 2, 1, "s", 1.0, Vector2(5, 12), "Unterstand 2×1")
	_gebaeude("unterstand", 3, 2, "s", 0.5, Vector2(9, 12), "Unterstand 50 %")
	_gebaeude("haus", 2, 3, "o", 1.0, Vector2(14, 12), "Tür Ost")
	_gebaeude("haus", 2, 3, "w", 1.0, Vector2(18, 12), "Tür West")
	_gebaeude("haus", 3, 2, "n", 1.0, Vector2(22, 12), "Tür Nord")
	_gebaeude("tempel", 2, 2, "s", 1.0, Vector2(27, 12), "unbekannte Art")


func _gebaeude(art: String, b: int, t: int, tuer: String, f: float, feld: Vector2, text: String) -> void:
	var g := Gebaeude.new()
	g.art = art
	g.breite = b
	g.tiefe_felder = t
	g.tuer = tuer
	g.fortschritt = f
	g.muster = int(feld.x + feld.y)
	g.position = Vector3((feld.x + b / 2.0) * FELD, 0, (feld.y + t / 2.0) * FELD)
	add_child(g)
	g.aufbauen()
	# Grundfläche als dunkler Rahmen auf dem Boden
	var boden := MeshInstance3D.new()
	var platte := PlaneMesh.new()
	platte.size = Vector2(b * FELD, t * FELD)
	boden.mesh = platte
	boden.position = g.position + Vector3(0, 0.02, 0)
	boden.material_override = _farbe(Color(0.5, 0.42, 0.3))
	add_child(boden)
	var schild := Label3D.new()
	schild.text = text
	schild.font_size = 96
	schild.pixel_size = 0.01
	schild.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	schild.position = Vector3(g.position.x, 0.4, (feld.y + t) * FELD + 1.4)
	schild.outline_size = 18
	add_child(schild)


func _farbe(c: Color) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.roughness = 0.95
	return m


func _umgebung() -> void:
	var himmel := ProceduralSkyMaterial.new()
	himmel.sky_top_color = Color(0.42, 0.56, 0.74)
	himmel.sky_horizon_color = Color(0.98, 0.8, 0.58)
	var sky := Sky.new()
	sky.sky_material = himmel
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.ssao_enabled = true
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	var sonne := DirectionalLight3D.new()
	sonne.light_energy = 1.6
	sonne.light_color = Color(1.0, 0.88, 0.72)
	sonne.shadow_enabled = true
	sonne.directional_shadow_max_distance = 200.0
	sonne.basis = Basis.looking_at(Vector3(-0.5, -0.7, -0.5).normalized(), Vector3.UP)
	add_child(sonne)
	var wiese := MeshInstance3D.new()
	var platte := PlaneMesh.new()
	platte.size = Vector2(200, 200)
	wiese.mesh = platte
	wiese.material_override = _farbe(Color(0.42, 0.53, 0.22))
	add_child(wiese)
	_kamera = Camera3D.new()
	_kamera.fov = 40
	add_child(_kamera)
	_kamera_setzen()


func _kamera_setzen() -> void:
	var r := Vector3(sin(_winkel) * cos(_neigung), sin(_neigung), cos(_winkel) * cos(_neigung))
	_kamera.position = _mitte + r * _abstand
	_kamera.look_at(_mitte, Vector3.UP)


func _process(_delta: float) -> void:
	if _foto == "":
		return
	_bilder += 1
	if _bilder == 20:
		get_viewport().get_texture().get_image().save_png(_foto)
		print("Bildschirmfoto: ", _foto)
		get_tree().quit()


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and event.button_mask & MOUSE_BUTTON_MASK_RIGHT:
		_winkel -= event.relative.x * 0.005
		_neigung = clampf(_neigung + event.relative.y * 0.005, 0.1, 1.5)
		_kamera_setzen()
	elif event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_WHEEL_UP:
			_abstand = maxf(8.0, _abstand * 0.9)
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			_abstand = minf(200.0, _abstand * 1.1)
		_kamera_setzen()
