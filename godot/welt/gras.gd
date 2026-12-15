extends MultiMeshInstance3D
## Dichtes, im Wind wogendes Gras um den Blickpunkt (Zielbild: üppige Wiese).
##
## Ein einziger MultiMesh mit Halmbüscheln in einem Quadrat von KACHEL Metern; gras.gdshader legt
## jedes Büschel in die Nähe der Kamera, ohne dass es in der Welt wandert, blendet nach außen aus
## und lässt es nur auf Wiese wachsen (Maske je Kartenfeld). Kosten: ein Zeichenaufruf, kein Schatten.
##
## `dichte` 0…1 (1 = Desktop, im Browser weniger; 0 = aus): --gras=0.5 bzw. ?gras=0.5.

const KACHEL := 80.0  # Meter – muss größer als die doppelte Sichtweite sein
const BUESCHEL_VOLL := 90000  # bei dichte 1 (je Büschel 5 Halme)
const HALME := 5

var dichte := 1.0
var _mat: ShaderMaterial
var _maske: Image
var _maske_tex: ImageTexture


func aufbauen(gelaende: Node3D, farbe: Texture2D, rauschen: Texture2D) -> void:
	var anzahl := int(BUESCHEL_VOLL * clampf(dichte, 0.0, 1.0))
	if anzahl <= 0:
		visible = false
		return
	var breite: int = gelaende.breite
	var hoehe: int = gelaende.hoehe
	_maske = Image.create(breite, hoehe, false, Image.FORMAT_L8)
	for y in hoehe:
		for x in breite:
			var z: String = gelaende.zeichen(x, y)
			_maske.set_pixel(x, y, Color(1, 1, 1) if z == "." else Color(0.55, 0.55, 0.55) if z == "T" else Color.BLACK)
	_maske_tex = ImageTexture.create_from_image(_maske)
	_mat = ShaderMaterial.new()
	_mat.shader = preload("res://welt/gras.gdshader")
	_mat.set_shader_parameter("maske", _maske_tex)
	_mat.set_shader_parameter("farbe", farbe)
	_mat.set_shader_parameter("rauschen", rauschen)
	_mat.set_shader_parameter("felder", Vector2(breite, hoehe))
	_mat.set_shader_parameter("kachel", KACHEL)
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = _bueschel()
	mm.instance_count = anzahl
	var zufall := RandomNumberGenerator.new()
	zufall.seed = 99
	for i in anzahl:
		var ort := Vector3(zufall.randf() * KACHEL, 0.0, zufall.randf() * KACHEL)
		var b := Basis(Vector3.UP, zufall.randf() * TAU).scaled(Vector3.ONE * zufall.randf_range(0.75, 1.3))
		mm.set_instance_transform(i, Transform3D(b, ort))
	multimesh = mm
	material_override = _mat
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	# Der Shader verschiebt die Büschel → nie wegen der Ausgangslage aussortieren
	custom_aabb = AABB(Vector3(-1000, -10, -1000), Vector3(2000 + breite * 2.5, 20, 2000 + hoehe * 2.5))


## Ein Büschel: HALME schmale, leicht gebogene Halme (je 3 Abschnitte, spitz zulaufend).
func _bueschel() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var z := RandomNumberGenerator.new()
	z.seed = 7
	for h in HALME:
		var w := z.randf() * TAU
		var fuss := Vector3(cos(w), 0, sin(w)) * z.randf_range(0.0, 0.09)
		var quer := Vector3(-sin(w + 1.2), 0, cos(w + 1.2))
		var neig := Vector3(cos(w), 0, sin(w)) * z.randf_range(0.05, 0.16)
		var laenge := z.randf_range(0.22, 0.42)
		var breite := z.randf_range(0.02, 0.032)
		var punkte: Array[Vector3] = []
		for s in 4:
			var t := s / 3.0
			var mitte := fuss + Vector3(0, laenge * t, 0) + neig * t * t
			var b := breite * (1.0 - t * 0.85)
			punkte.append(mitte - quer * b)
			punkte.append(mitte + quer * b)
		for s in 3:
			var a := punkte[s * 2]
			var b := punkte[s * 2 + 1]
			var c := punkte[s * 2 + 2]
			var d := punkte[s * 2 + 3]
			for p in [a, b, c, b, d, c]:
				st.set_normal(Vector3.UP)
				st.add_vertex(p)
	return st.commit()


## Kamera-Blickpunkt und -abstand: Sichtweite wächst mit dem Abstand, aus großer Höhe aus.
func _process(_delta: float) -> void:
	if _mat == null:
		return
	var kamera := get_viewport().get_camera_3d()
	if kamera == null:
		return
	var abstand: float = kamera.get("abstand") if kamera.get("abstand") != null else 50.0
	var ziel: Vector3 = kamera.get("ziel") if kamera.get("ziel") != null else kamera.global_position
	visible = abstand < 110.0
	_mat.set_shader_parameter("mitte", ziel)
	_mat.set_shader_parameter("sichtweite", clampf(abstand * 0.75, 14.0, KACHEL * 0.48))


## Kein Gras mehr in diesem Rechteck (Meter, x/z) – Gebäude, Orte.
func freiraeumen(r: Rect2) -> void:
	if _maske == null:
		return
	var x0 := maxi(0, int(floor(r.position.x / 2.5)))
	var y0 := maxi(0, int(floor(r.position.y / 2.5)))
	var x1 := mini(_maske.get_width() - 1, int(ceil(r.end.x / 2.5)) - 1)
	var y1 := mini(_maske.get_height() - 1, int(ceil(r.end.y / 2.5)) - 1)
	for y in range(y0, y1 + 1):
		for x in range(x0, x1 + 1):
			_maske.set_pixel(x, y, Color.BLACK)
	_maske_tex.update(_maske)
