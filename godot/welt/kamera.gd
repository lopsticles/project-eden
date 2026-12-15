extends Camera3D
## Freie Kamera über dem Dorf: W/A/S/D oder Pfeile verschieben, Q/E drehen,
## rechte Maustaste ziehen = drehen/neigen, mittlere = verschieben, Mausrad = zoomen.
## Ist jemand im Bild angeklickt, folgt die Kamera ihm; Verschieben beendet das Folgen.

var ziel := Vector3.ZERO
var winkel := deg_to_rad(-30.0)
var neigung := deg_to_rad(42.0)
var abstand := 55.0
var grenze_min := Vector3(-20, 0, -20)
var grenze_max := Vector3(200, 0, 200)
var _attribute: CameraAttributesPractical
var _fahrt: Tween
var folgen: Node3D = null  # die Figur, der der Blickpunkt nachgleitet (null = frei)
const NACHFUEHREN := 4.0  # je Sekunde: wie schnell der Blickpunkt der Figur nachgleitet


func _ready() -> void:
	fov = 35.0
	far = 800.0
	# Tiefenunschärfe wie ein Miniatur-Foto (Zielbild): scharf um den Blickpunkt, Vorder- und
	# Hintergrund weich. Gibt es nur in Forward+/Mobile – im Browser (Kompatibilität) wirkungslos.
	_attribute = CameraAttributesPractical.new()
	_attribute.dof_blur_far_enabled = true
	_attribute.dof_blur_near_enabled = true
	_attribute.dof_blur_amount = 0.06
	attributes = _attribute
	_setzen()


func _setzen() -> void:
	ziel = ziel.clamp(grenze_min, grenze_max)
	var r := Vector3(sin(winkel) * cos(neigung), sin(neigung), cos(winkel) * cos(neigung))
	position = ziel + r * abstand
	look_at(ziel, Vector3.UP)
	if _attribute:
		# scharf von 0,45 bis 1,7 × Abstand, dann weich auslaufend (die Entfernungen kosten keine
		# Leistung – nur Stärke und Qualität der Unschärfe)
		_attribute.dof_blur_far_distance = abstand * 1.7
		_attribute.dof_blur_far_transition = abstand * 1.3
		_attribute.dof_blur_near_distance = abstand * 0.45
		_attribute.dof_blur_near_transition = abstand * 0.25


## Einer Figur folgen (null = nicht mehr folgen). Drehen und Zoomen bleiben frei möglich.
func verfolgen(f: Node3D) -> void:
	folgen = f
	if f and _fahrt:
		_fahrt.kill()


## Weich zu einem Punkt gleiten (Bewohner aus der Liste gewählt).
func hinfahren(punkt: Vector3) -> void:
	if _fahrt:
		_fahrt.kill()
	_fahrt = create_tween().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	_fahrt.tween_method(_fahren, ziel, Vector3(punkt.x, 0.0, punkt.z), 0.7)


func _fahren(p: Vector3) -> void:
	ziel = p
	_setzen()


func _process(delta: float) -> void:
	if get_viewport().gui_get_focus_owner() is LineEdit:
		return  # Tippen im Schlüsselfeld oder in einer Mengenangabe bewegt nicht die Kamera
	var v := Vector2(
		Input.get_axis("ui_left", "ui_right") + float(Input.is_key_pressed(KEY_D)) - float(Input.is_key_pressed(KEY_A)),
		Input.get_axis("ui_up", "ui_down") + float(Input.is_key_pressed(KEY_S)) - float(Input.is_key_pressed(KEY_W)))
	var drehen := float(Input.is_key_pressed(KEY_E)) - float(Input.is_key_pressed(KEY_Q))
	if v != Vector2.ZERO or drehen != 0.0:
		var vor := Vector3(-sin(winkel), 0, -cos(winkel))
		var rechts := Vector3(cos(winkel), 0, -sin(winkel))
		ziel += (rechts * v.x - vor * v.y) * abstand * 0.9 * delta
		winkel += drehen * 1.6 * delta
		if v != Vector2.ZERO:
			folgen = null  # selbst verschoben: nicht mehr folgen
		_setzen()
	if not is_instance_valid(folgen):
		folgen = null  # auch, wenn die Figur entfernt wurde
	if folgen:
		var p := folgen.global_position
		ziel = ziel.lerp(Vector3(p.x, 0.0, p.z), minf(1.0, delta * NACHFUEHREN))
		_setzen()


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		if event.button_mask & MOUSE_BUTTON_MASK_RIGHT:
			winkel -= event.relative.x * 0.006
			neigung = clamp(neigung + event.relative.y * 0.004, deg_to_rad(12.0), deg_to_rad(85.0))
			_setzen()
		elif event.button_mask & MOUSE_BUTTON_MASK_MIDDLE:
			var vor := Vector3(-sin(winkel), 0, -cos(winkel))
			var rechts := Vector3(cos(winkel), 0, -sin(winkel))
			ziel += (-rechts * event.relative.x + vor * event.relative.y) * abstand * 0.0016
			folgen = null
			_setzen()
	elif event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_WHEEL_UP:
			abstand = max(abstand * 0.9, 6.0)
			_setzen()
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			abstand = min(abstand * 1.1, 260.0)
			_setzen()
