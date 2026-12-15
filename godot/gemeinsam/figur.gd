class_name Figur
extends Node3D
## Bewohner als Gliederpuppe (Modelle aus blender/figuren/figuren.py).
##
## Teile mit Gelenk: <name>_rumpf (Hüfte), _kopf (Hals), _arm_l/_arm_r (Schulter) mit
## _unterarm_l/_r (Ellbogen), _bein_l/_bein_r (Hüfte) mit _unterschenkel_l/_r (Knie), dazu _rock
## (Hüfte, nur mit Rock/Kittel/Schürze): bleibt beim Bücken hängen und folgt den Beinen. Vorne ist +z.
##
## Zustände (`art`): stehen, gehen, reden, schlafen, spielen (Kinder) und je Arbeit eine eigene
## Bewegung mit Werkzeug: holzen (Axt, einhändig auf den Hackklotz), steine (kniend mit Hammer
## und Meißel), bauen und werkzeug (Hammer), saeen (Saatbeutel, Wurf zur Seite), ernten (gebückt
## mit Sichel), sammeln (in den Korb), einbrechen, trinken (Becher), essen (Brot).
## "arbeiten" ist der alte Name: mit `axt` = holzen, sonst sammeln.
## Wechsel zwischen Zuständen werden weich überblendet; jede Figur hat ihr eigenes Tempo und
## ihre eigenen Gewohnheiten im Stehen (`eigen`).
##
## `farben`: Rolle → Farbe (haut, haar, oberteil, hose, rock, schuerze, weste, hut, tuch) färbt
## die Materialien „rolle:…“ des Modells um. `groesse` skaliert die ganze Figur (Kinder, Statur),
## `kopf` nur den Kopf, `schwanger` zeigt einen Bauch, `alt` (0–1) beugt Rücken und Knie.
##
## Zwei Arten der Steuerung:
##  - fester Weg (`weg`, hin und zurück) – für den Stiltest,
##  - von außen: `fahre_zu(ort)` gleitet weich zum nächsten Ort aus der Simulation und zeigt dabei
##    die Gehbewegung; angekommen gilt wieder `art`.

const ORDNER := "res://modelle/figuren/"
const TEILE := ["kopf", "rumpf", "arm_l", "arm_r", "unterarm_l", "unterarm_r", "bein_l", "bein_r",
	"unterschenkel_l", "unterschenkel_r"]
const SUCHEN := TEILE + ["rock"]
const AM_RUMPF := ["kopf", "arm_l", "arm_r"]
# wie stark Kopf und Arme die Beugung des Rumpfs ausgleichen (1 = ganz): der Kopf neigt sich
# ein wenig mit, das sieht natürlicher aus
const AUSGLEICH := {"kopf": 0.7, "arm_l": 1.0, "arm_r": 1.0}
const UEBERGANG := 0.45  # s, Überblenden zwischen zwei Haltungen
const GEHEN := 1.4  # m/s – natürliches Gehtempo, wenn bis zum nächsten Takt viel Zeit ist
const WERKZEUG := {
	"holzen": ["axt"], "steine": ["hammer", "meissel"], "bauen": ["hammer"], "werkzeug": ["hammer"],
	"ernten": ["sichel"], "saeen": ["beutel"], "sammeln": ["korb"], "trinken": ["becher"],
	"essen": ["brot"],
}

var modell := "bauer"
var art := "stehen"
var axt := false  # alter Schalter: mit art "arbeiten" = holzen
var groesse := 1.0:
	set(wert):
		groesse = wert
		scale = Vector3.ONE * wert
var kopf := 1.0:
	set(wert):
		kopf = wert
		var k: Node3D = _teile.get("kopf")
		if k:
			k.scale = Vector3.ONE * wert
var schwanger := false:
	set(wert):
		schwanger = wert
		if _bauch:
			_bauch.visible = wert
var farben := {}:
	set(wert):
		if wert == farben:
			return
		farben = wert
		if _koerper:
			_umfaerben()
var alt := 0.0  # 0 = jung, 1 = gebeugt
var eigen := -1:  # Startwert für Tempo und Gewohnheiten (−1 = zufällig)
	set(wert):
		eigen = wert
		_eigenarten()
var weg: Array[Vector3] = []
var blick := NAN  # Blickrichtung im Stand (Winkel um die Hochachse), NAN = beibehalten
var tempo := 1.3  # m/s beim festen Weg
var ausgewaehlt := false:
	set(wert):
		ausgewaehlt = wert
		if _ring_knoten:
			_ring_knoten.visible = wert

var _teile := {}
var _koerper: Node3D
var _haende := {}  # "l"/"r" → Node3D am Handgelenk (Werkzeug)
var _werkzeuge := {}  # Name → Node3D
var _ring_knoten: MeshInstance3D
var _bauch: MeshInstance3D
var _modell_mass := 1.0  # Kindermodelle sind kleiner gebaut
var _zeit := 0.0
var _ziel := 1
var _richtung := 1
# Steuerung von außen
var _soll := Vector3.ZERO
var _hat_soll := false
var _geschwindigkeit := 0.0
var _laeuft := false
var _start_ab := 0.0  # _zeit, ab der losgegangen wird (versetzt: nicht alle zugleich)
# Haltung
var _modus := ""
var _von := {}  # Haltung beim letzten Wechsel
var _jetzt := {}  # zuletzt angewandte Haltung
var _wechsel := 1.0  # s seit dem letzten Wechsel
# Eigenarten
var _takt := 1.0  # eigenes Arbeitstempo
var _ruhe := 0  # Haltung im Stehen
var _ruhe_bis := 0.0
var _gewohnheiten: Array[int] = [0, 1]
var _zufall := RandomNumberGenerator.new()


func _ready() -> void:
	if eigen < 0:
		eigen = randi() % 100000
	_zeit = _zufall.randf() * 10.0
	_koerper = load(ORDNER + modell + ".glb").instantiate()
	add_child(_koerper)
	var stapel: Array[Node] = [_koerper]
	while not stapel.is_empty():
		var k: Node = stapel.pop_back()
		stapel.append_array(k.get_children())
		for teil in SUCHEN:
			if k.name.ends_with("_" + teil):
				_teile[teil] = k
	var rumpf: Node3D = _teile.get("rumpf")
	if rumpf:
		_modell_mass = rumpf.position.y / 0.86
		# Kopf und Arme hängen am Rumpf: beugt er sich vor, gehen Hals und Schultern mit
		# (sonst klafft am Hals eine Lücke). Ihre Drehung gleicht _anwenden() wieder aus.
		for teil in AM_RUMPF:
			if _teile.has(teil):
				(_teile[teil] as Node3D).reparent(rumpf, true)
	_umfaerben()
	_haende_bauen()
	_bauch_bauen()
	_bauch.visible = schwanger
	kopf = kopf
	scale = Vector3.ONE * groesse
	_ring_bauen()
	_ring_knoten.visible = ausgewaehlt
	if not weg.is_empty():
		position = weg[0]


func _eigenarten() -> void:
	_zufall.seed = hash(eigen * 7919 + 13)
	_takt = _zufall.randf_range(0.85, 1.15)
	# jeder hat zwei, drei Lieblingshaltungen im Stehen
	_gewohnheiten = [0]
	for h in [1, 2, 3]:
		if _zufall.randf() < 0.45:
			_gewohnheiten.append(h)
	if _gewohnheiten.size() == 1:
		_gewohnheiten.append(1 + _zufall.randi() % 3)


## Wohin die Figur gerade gleitet (oder wo sie steht).
func ziel_ort() -> Vector3:
	return _soll if _hat_soll else position


## Weich zu `ort` gleiten (Simulationstakt). `dauer` = Zeit bis zur Ankunft;
## `sofort` versetzt ohne Gleiten (große Sprünge).
func fahre_zu(ort: Vector3, dauer := 0.25, sofort := false) -> void:
	if sofort or not _hat_soll:
		position = ort
		_soll = ort
		_hat_soll = true
		_laeuft = false
		return
	if ort.distance_to(_soll) < 0.05:
		return  # gleiches Ziel (Takt ohne Bewegung, z. B. neue Rede): Gang nicht neu ansetzen
	_soll = ort
	var d := (ort - position).length()
	if dauer > 2.0:
		# Langsames Tempo (ein Takt = eine Simulationsstunde, bei 1 Tag/Std. 150 s): im normalen
		# Schritt gehen und irgendwann während der Stunde losgehen – so ist das Dorf ständig in
		# Bewegung statt alle zugleich; rechtzeitig vor dem nächsten Takt da.
		_geschwindigkeit = maxf(GEHEN, d / (dauer * 0.7))
		var spielraum := maxf(dauer * 0.9 - d / _geschwindigkeit, 0.0)
		_start_ab = _zeit + randf() * spielraum
	else:
		_geschwindigkeit = d / max(dauer, 0.05)
		_start_ab = 0.0
	_laeuft = d > 0.05


# --- Aussehen ---------------------------------------------------------------------------------

static var _material_vorrat := {}  # "rolle:farbe" → Material (geteilt zwischen allen Figuren)

## Stoffstruktur je Rolle bzw. für feste Materialien ohne Rolle (Modelle.TEXTUREN), im Raum des
## Körperteils projiziert, damit der Stoff beim Bewegen nicht über die Figur wandert.
const STOFFE := {
	"oberteil": "leinen", "schuerze": "leinen", "hose": "wolle", "rock": "wolle", "weste": "wolle",
	"leder": "leder", "schuh": "leder", "leinen": "leinen", "tuch": "leinen", "hut": "filz",
	"stroh": "stroh", "metall": "eisen",
}
const STOFF_KACHEL := 1.6  # Kacheln je Meter


func _umfaerben() -> void:
	var stapel: Array[Node] = [_koerper]
	while not stapel.is_empty():
		var k: Node = stapel.pop_back()
		stapel.append_array(k.get_children())
		if not (k is MeshInstance3D) or (k as MeshInstance3D).mesh == null:
			continue
		var m: MeshInstance3D = k
		for i in m.mesh.get_surface_count():
			var basis := m.mesh.surface_get_material(i)
			if basis == null:
				continue
			var rolle := basis.resource_name.get_slice(":", 0)
			if not basis.resource_name.contains(":") or not farben.has(rolle):
				# feste Farbe aus dem Modell (auch Rollen ohne eigene Farbe, z. B. Hut); Stoff,
				# Leder, Stroh und Eisen bekommen trotzdem ihre Struktur
				var fest: Material = null
				var stoff: String = STOFFE.get(basis.resource_name, STOFFE.get(rolle, ""))
				if stoff != "" and basis is BaseMaterial3D:
					fest = _material_vorrat.get(basis.resource_name)
					if fest == null:
						fest = basis.duplicate()
						Modelle.strukturieren(fest, stoff, STOFF_KACHEL, false)
						_material_vorrat[basis.resource_name] = fest
				m.set_surface_override_material(i, fest)
				continue
			var farbe: Color = farben[rolle]
			var schluessel := "%s:%s" % [rolle, farbe.to_html(false)]
			var mat: Material = _material_vorrat.get(schluessel)
			if mat == null:
				mat = basis.duplicate()
				if mat is BaseMaterial3D:
					var bm := mat as BaseMaterial3D
					bm.albedo_color = farbe
					if STOFFE.has(rolle):
						Modelle.strukturieren(bm, STOFFE[rolle], STOFF_KACHEL, false)
				_material_vorrat[schluessel] = mat
			m.set_surface_override_material(i, mat)


func _bauch_bauen() -> void:
	# runder Bauch vorne am Rumpf, in der Farbe des Oberteils (erste Fläche des Rumpfs)
	_bauch = MeshInstance3D.new()
	var kugel := SphereMesh.new()
	kugel.radius = 0.5
	kugel.height = 1.0
	_bauch.mesh = kugel
	_bauch.scale = Vector3(0.34, 0.32, 0.28) * _modell_mass
	_bauch.position = Vector3(0, 0.17, 0.09) * _modell_mass
	var rumpf: Node3D = _teile.get("rumpf")
	if rumpf == null:
		return
	var flaeche := _erstes_mesh(rumpf)
	if flaeche and flaeche.mesh and flaeche.mesh.get_surface_count() > 0:
		_bauch.material_override = flaeche.get_active_material(0)
	rumpf.add_child(_bauch)


static func _erstes_mesh(k: Node) -> MeshInstance3D:
	if k is MeshInstance3D:
		return k
	for c in k.get_children():
		var m := _erstes_mesh(c)
		if m:
			return m
	return null


func _ring_bauen() -> void:
	# Auswahlring wie im Zielbild (God Mode)
	_ring_knoten = MeshInstance3D.new()
	var torus := TorusMesh.new()
	torus.inner_radius = 0.42
	torus.outer_radius = 0.5
	_ring_knoten.mesh = torus
	_ring_knoten.position.y = 0.03
	_ring_knoten.scale.y = 0.3
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(1.0, 0.82, 0.3)
	mat.emission_enabled = true
	mat.emission = Color(1.0, 0.75, 0.25)
	mat.emission_energy_multiplier = 1.5
	_ring_knoten.material_override = mat
	add_child(_ring_knoten)


# --- Werkzeug ---------------------------------------------------------------------------------

static var _werkstoffe := {}


static func _stoff(name: String) -> StandardMaterial3D:
	if not _werkstoffe.has(name):
		var m := StandardMaterial3D.new()
		match name:
			"holz":
				m.albedo_color = Color(0.5, 0.34, 0.2)
			"eisen":
				m.albedo_color = Color(0.45, 0.45, 0.47)
				m.metallic = 0.6
				m.roughness = 0.4
			"korb":
				m.albedo_color = Color(0.62, 0.46, 0.26)
			"stoff":
				m.albedo_color = Color(0.76, 0.68, 0.52)
			"brot":
				m.albedo_color = Color(0.72, 0.5, 0.26)
			"ton":
				m.albedo_color = Color(0.62, 0.36, 0.24)
		_werkstoffe[name] = m
	return _werkstoffe[name]


static func _stueck(eltern: Node3D, mesh: Mesh, stoff: String, ort: Vector3, dreh := Vector3.ZERO) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	m.mesh = mesh
	m.material_override = _stoff(stoff)
	m.position = ort
	m.rotation = dreh
	eltern.add_child(m)
	return m


static func _stab(laenge: float, r: float) -> CylinderMesh:
	var c := CylinderMesh.new()
	c.top_radius = r
	c.bottom_radius = r * 1.1
	c.height = laenge
	c.radial_segments = 8
	c.rings = 1
	return c


static func _klotz(groesse: Vector3) -> BoxMesh:
	var b := BoxMesh.new()
	b.size = groesse
	return b


func _haende_bauen() -> void:
	# Handgelenk-Knoten an den Unterarmen; Werkzeug zeigt in Ruhe (Drehung 0) den Unterarm
	# entlang nach unten. Lage der Hand relativ zum Ellbogen wie in blender/figuren.
	for seite in ["l", "r"]:
		var ua: Node3D = _teile.get("unterarm_" + seite)
		var h := Node3D.new()
		h.position = Vector3(0.01 if seite == "l" else -0.01, -0.25, 0.06) * _modell_mass
		if ua:
			ua.add_child(h)
		else:
			add_child(h)
		_haende[seite] = h
	var r: Node3D = _haende["r"]
	var l: Node3D = _haende["l"]
	# Axt: Stiel nach unten, Blatt am Ende, Schneide zeigt beim Schlag nach vorne (lokal −z)
	var axt_k := Node3D.new()
	r.add_child(axt_k)
	_stueck(axt_k, _stab(0.7, 0.019), "holz", Vector3(0, -0.25, 0))
	_stueck(axt_k, _klotz(Vector3(0.03, 0.13, 0.15)), "eisen", Vector3(0, -0.53, -0.07))
	_werkzeuge["axt"] = axt_k
	# Hammer: kurzer Stiel, Kopf quer
	var hammer := Node3D.new()
	r.add_child(hammer)
	_stueck(hammer, _stab(0.36, 0.016), "holz", Vector3(0, -0.12, 0))
	_stueck(hammer, _klotz(Vector3(0.05, 0.05, 0.14)), "eisen", Vector3(0, -0.29, -0.02))
	_werkzeuge["hammer"] = hammer
	# Meißel in der linken Hand
	var meissel := Node3D.new()
	l.add_child(meissel)
	_stueck(meissel, _stab(0.2, 0.012), "eisen", Vector3(0, -0.06, 0))
	_werkzeuge["meissel"] = meissel
	# Sichel: Griff, dann ein Bogen aus Eisen nach vorne
	var sichel := Node3D.new()
	r.add_child(sichel)
	_stueck(sichel, _stab(0.16, 0.017), "holz", Vector3(0, -0.04, 0))
	for i in 6:
		var w := -0.3 + i * 0.42
		var ort := Vector3(0, -0.12 - sin(w + 0.3) * 0.13, 0.13 - cos(w + 0.3) * 0.13 + 0.0)
		_stueck(sichel, _klotz(Vector3(0.008, 0.075, 0.03)), "eisen", ort, Vector3(-(w + 0.3), 0, 0))
	_werkzeuge["sichel"] = sichel
	# Becher und Brot
	var becher := Node3D.new()
	r.add_child(becher)
	_stueck(becher, _stab(0.1, 0.035), "ton", Vector3(0, -0.04, 0.05))
	_werkzeuge["becher"] = becher
	var brot := Node3D.new()
	r.add_child(brot)
	var laib := SphereMesh.new()
	laib.radius = 0.06
	laib.height = 0.08
	_stueck(brot, laib, "brot", Vector3(0, -0.04, 0.05))
	_werkzeuge["brot"] = brot
	# Saatbeutel an der linken Hüfte, Korb neben der Figur auf dem Boden
	var beutel := Node3D.new()
	var rumpf: Node3D = _teile.get("rumpf")
	if rumpf:
		rumpf.add_child(beutel)
	else:
		add_child(beutel)
	var sack := SphereMesh.new()
	sack.radius = 0.11
	sack.height = 0.24
	_stueck(beutel, sack, "stoff", Vector3(0.21, 0.02, 0.06) * _modell_mass)
	_stueck(beutel, _stab(0.42, 0.01), "stoff", Vector3(0.05, 0.3, 0.0) * _modell_mass, Vector3(0, 0, 0.75))
	_werkzeuge["beutel"] = beutel
	var korb := Node3D.new()
	add_child(korb)
	var k := CylinderMesh.new()
	k.top_radius = 0.2
	k.bottom_radius = 0.15
	k.height = 0.24
	_stueck(korb, k, "korb", Vector3(0.45, 0.12, 0.3))
	var inhalt := SphereMesh.new()
	inhalt.radius = 0.17
	inhalt.height = 0.12
	_stueck(korb, inhalt, "brot", Vector3(0.45, 0.22, 0.3))
	_werkzeuge["korb"] = korb
	_werkzeug_zeigen([])


func _werkzeug_zeigen(namen: Array) -> void:
	for n in _werkzeuge:
		(_werkzeuge[n] as Node3D).visible = n in namen


# --- Haltung ----------------------------------------------------------------------------------

func _process(delta: float) -> void:
	_zeit += delta
	_wechsel += delta
	var modus := _bewegen(delta)
	var ziel := _haltung(modus)
	if modus != _modus:
		_modus = modus
		_von = _jetzt.duplicate()
		_wechsel = 0.0
	_anwenden(ziel)


## Bewegt die Figur (Gleiten oder fester Weg) und gibt den Modus der Haltung zurück.
func _bewegen(delta: float) -> String:
	if _hat_soll:
		if _zeit >= _start_ab:
			_gleiten(delta)
		if _laeuft and _zeit >= _start_ab:
			return "gehen"
		if not is_nan(blick):
			rotation.y = lerp_angle(rotation.y, blick, min(1.0, delta * 6.0))
	elif art == "gehen":
		_fester_weg(delta)
		return "gehen"
	var a := art
	if a == "arbeiten":
		a = "holzen" if axt else "sammeln"
	if a in ["stehen", "gehen"]:
		if _zeit >= _ruhe_bis:
			_ruhe = _gewohnheiten[_zufall.randi() % _gewohnheiten.size()]
			_ruhe_bis = _zeit + _zufall.randf_range(8.0, 22.0)
		return "stehen:%d" % _ruhe
	return a


func _haltung(modus: String) -> Dictionary:
	var name := modus.get_slice(":", 0)
	_werkzeug_zeigen(WERKZEUG.get(name, []))
	match name:
		"gehen":
			return _gehen(clamp(_geschwindigkeit if _hat_soll else tempo, 0.8, 3.0))
		"stehen":
			return _stehen(int(modus.get_slice(":", 1)))
		"reden":
			return _reden()
		"schlafen":
			return _schlafen()
		"spielen":
			return _spielen()
		"holzen":
			return _holzen()
		"steine":
			return _steine()
		"bauen":
			return _haemmern(false)
		"werkzeug":
			return _haemmern(true)
		"saeen":
			return _saeen()
		"ernten":
			return _ernten()
		"sammeln":
			return _sammeln()
		"einbrechen":
			return _einbrechen()
		"trinken":
			return _trinken()
		"essen":
			return _essen()
	return _stehen(0)


func _anwenden(ziel: Dictionary) -> void:
	var w := smoothstep(0.0, UEBERGANG, _wechsel)
	var pose := {}
	for k in ziel:
		var nach = ziel[k]
		pose[k] = lerp(_von.get(k, nach * 0.0), nach, w) if w < 1.0 else nach
	for k in _von:
		if not pose.has(k) and w < 1.0:
			pose[k] = lerp(_von[k], _von[k] * 0.0, w)
	_jetzt = pose
	var null3 := Vector3.ZERO
	# alte Leute gehen etwas gebeugt
	var beuge_alt := Vector3(0.16 * alt, 0, 0) if _modus != "schlafen" else null3
	var rumpf: Node3D = _teile.get("rumpf")
	var r: Vector3 = pose.get("rumpf", null3) + beuge_alt
	if rumpf:
		rumpf.rotation = r
	for teil in TEILE:
		if teil == "rumpf":
			continue
		var n: Node3D = _teile.get(teil)
		if n == null:
			continue
		var d: Vector3 = pose.get(teil, null3)
		if teil == "kopf" and _modus != "schlafen":
			d.x -= 0.08 * alt
		if teil.begins_with("unterschenkel") and _modus != "schlafen":
			d.x += 0.12 * alt
		if teil.begins_with("bein") and _modus != "schlafen":
			d.x -= 0.06 * alt
		if teil in AM_RUMPF:
			d -= Vector3(r.x, 0.0, r.z) * AUSGLEICH[teil]
		n.rotation = d
	var rock: Node3D = _teile.get("rock")
	if rock:
		# Ein Viertel der Beugung des Oberkörpers, dazu das weniger vorgestellte Bein: Beim Gehen
		# (ein Bein vor, eins zurück) bleibt der Rock ruhig, beim Hocken oder Knien hebt er sich
		# vorne. Die Drehung des Oberkörpers macht er zur Hälfte mit, damit die Taille nicht schert.
		var beine: float = minf(maxf((pose.get("bein_l", null3) as Vector3).x, (pose.get("bein_r", null3) as Vector3).x), 0.0)
		rock.rotation = Vector3(clampf(r.x * 0.25 + beine * 0.6, -0.9, 0.5), r.y * 0.5, r.z * 0.5)
	for seite in _haende:
		(_haende[seite] as Node3D).rotation = pose.get("hand_" + seite, null3)
	if _koerper:
		_koerper.position = pose.get("k_pos", null3) * _modell_mass
		_koerper.rotation = pose.get("k_rot", null3)


func _gleiten(delta: float) -> void:
	var d := _soll - position
	d.y = 0.0
	var schritt := _geschwindigkeit * delta
	if d.length() <= max(schritt, 0.01):
		position = _soll
		_laeuft = false
		return
	_laeuft = true
	position += d.normalized() * schritt
	rotation.y = lerp_angle(rotation.y, atan2(d.x, d.z), min(1.0, delta * 10.0))


func _fester_weg(delta: float) -> void:
	if weg.size() < 2:
		return
	var ziel := weg[_ziel]
	var d := ziel - position
	d.y = 0.0
	var schritt := tempo * delta
	if d.length() <= schritt:
		position = ziel
		if _ziel + _richtung < 0 or _ziel + _richtung >= weg.size():
			_richtung = -_richtung
		_ziel += _richtung
	else:
		position += d.normalized() * schritt
		rotation.y = lerp_angle(rotation.y, atan2(d.x, d.z), min(1.0, delta * 8.0))


# --- Hilfen für Haltungen -----------------------------------------------------------------------

static func V(x: float, y := 0.0, z := 0.0) -> Vector3:
	return Vector3(x, y, z)


## Anteil 0..1 im Takt der Länge `dauer` (Sekunden), im eigenen Tempo der Figur.
func _phase(dauer: float) -> float:
	return fposmod(_zeit * _takt / dauer, 1.0)


## Schlüsselbilder: `schluessel` = [[zeit 0..1, {teil: wert}], …] aufsteigend; jedes Bild ergänzt
## `basis`. Zwischen zwei Bildern weich (langsam an, langsam aus), nach dem letzten zurück zum ersten.
static func _kurve(basis: Dictionary, schluessel: Array, t: float) -> Dictionary:
	var n := schluessel.size()
	var i := -1
	for j in n:
		if schluessel[j][0] <= t:
			i = j
	var a: Array = schluessel[posmod(i, n)]
	var b: Array = schluessel[(i + 1) % n]
	var ta: float = a[0] if i >= 0 else a[0] - 1.0
	var tb: float = b[0] if i + 1 < n else b[0] + 1.0
	var u := clampf((t - ta) / maxf(tb - ta, 0.0001), 0.0, 1.0)
	u = u * u * (3.0 - 2.0 * u)
	var aus := basis.duplicate()
	for k in aus:
		var va = a[1].get(k, basis[k])
		var vb = b[1].get(k, basis[k])
		aus[k] = lerp(va, vb, u)
	return aus


## Grundhaltung: aufrecht, Arme locker, Ellbogen leicht gebeugt.
static func _grund() -> Dictionary:
	return {
		"kopf": V(0), "rumpf": V(0),
		"arm_l": V(0, 0, 0.07), "arm_r": V(0, 0, -0.07),
		"unterarm_l": V(-0.12), "unterarm_r": V(-0.12),
		"bein_l": V(0), "bein_r": V(0), "unterschenkel_l": V(0), "unterschenkel_r": V(0),
		"hand_l": V(0), "hand_r": V(0), "k_pos": V(0), "k_rot": V(0),
	}


# --- Haltungen ----------------------------------------------------------------------------------

func _gehen(geschw: float) -> Dictionary:
	# Schrittfrequenz passend zur Geschwindigkeit; Beine und Arme gegengleich, Knie beugen sich
	# beim Vorschwingen, Ellbogen beim Vorschwingen des Arms, Körper hebt sich beim Durchschwingen
	var g := _grund()
	var p := _zeit * geschw * 4.2
	var s := sin(p)
	var c := cos(p)
	var weite := clampf(geschw / 1.4, 0.7, 1.3) * (0.8 if _teile.has("rock") else 1.0)
	g["bein_l"] = V(-s * 0.45 * weite)
	g["bein_r"] = V(s * 0.45 * weite)
	g["unterschenkel_l"] = V(0.08 + 0.75 * pow(maxf(c, 0.0), 1.5) * weite)
	g["unterschenkel_r"] = V(0.08 + 0.75 * pow(maxf(-c, 0.0), 1.5) * weite)
	g["arm_l"] = V(s * 0.38 * weite, 0, 0.07)
	g["arm_r"] = V(-s * 0.38 * weite, 0, -0.07)
	g["unterarm_l"] = V(-0.22 - 0.4 * maxf(-s, 0.0))
	g["unterarm_r"] = V(-0.22 - 0.4 * maxf(s, 0.0))
	g["rumpf"] = V(0.05, s * 0.07, c * 0.02)
	g["kopf"] = V(0.02, -s * 0.05 + sin(p * 0.21) * 0.15, 0)
	g["k_pos"] = V(0, absf(c) * 0.03 - 0.015, 0)
	return g


func _stehen(art_ruhe: int) -> Dictionary:
	# Atmen, Gewicht verlagern, gelegentlich umschauen; dazu eine von vier Gewohnheiten:
	# 0 Arme hängen, 1 Hände in die Hüften, 2 Hände auf dem Rücken, 3 Arme verschränkt
	var g := _grund()
	var atem := sin(_zeit * 1.6)
	var gewicht := smoothstep(-0.6, 0.6, sin(_zeit * 0.13 + float(eigen % 7)))  # 0 = links, 1 = rechts
	g["unterschenkel_l"] = V(0.18 * gewicht)
	g["bein_l"] = V(-0.06 * gewicht, 0, 0.03 * gewicht)
	g["unterschenkel_r"] = V(0.18 * (1.0 - gewicht))
	g["bein_r"] = V(-0.06 * (1.0 - gewicht), 0, -0.03 * (1.0 - gewicht))
	g["rumpf"] = V(0.01 * atem, 0, (gewicht - 0.5) * 0.06)
	g["k_pos"] = V((0.5 - gewicht) * 0.04, -0.01, 0)
	g["kopf"] = V(0.03 * sin(_zeit * 0.31), sin(_zeit * 0.4) * 0.5 * smoothstep(0.3, 0.8, sin(_zeit * 0.23)), 0)
	match art_ruhe:
		1:  # Hände in die Hüften: Ellbogen nach außen, Unterarme nach innen
			g["arm_l"] = V(0.15, -0.9, 0.55)
			g["arm_r"] = V(0.15, 0.9, -0.55)
			g["unterarm_l"] = V(-1.75)
			g["unterarm_r"] = V(-1.75)
		2:  # Hände auf dem Rücken
			g["arm_l"] = V(0.35, 0.9, 0.12)
			g["arm_r"] = V(0.35, -0.9, -0.12)
			g["unterarm_l"] = V(-1.35)
			g["unterarm_r"] = V(-1.35)
		3:  # Arme vor der Brust verschränkt
			g["arm_l"] = V(-0.35, -1.2, 0.18)
			g["arm_r"] = V(-0.3, 1.2, -0.18)
			g["unterarm_l"] = V(-1.95)
			g["unterarm_r"] = V(-1.85)
		_:
			g["arm_l"] = V(0.03 * atem, 0, 0.08)
			g["arm_r"] = V(-0.03 * atem, 0, -0.08)
			g["unterarm_l"] = V(-0.15 - 0.03 * atem)
			g["unterarm_r"] = V(-0.15 + 0.03 * atem)
	return g


func _reden() -> Dictionary:
	# Gesten mit beiden Händen, mal die eine, mal die andere; Nicken, Gewicht verlagern
	var g := _grund()
	var t := _zeit * _takt
	var a := maxf(sin(t * 2.1), 0.0)
	var b := maxf(sin(t * 1.7 + 2.0), 0.0)
	var offen := smoothstep(0.6, 0.95, sin(t * 0.37))  # ab und zu beide Hände offen zur Seite
	g["arm_r"] = V(-0.35 - 0.45 * a, 0.3, -0.12 - 0.35 * offen)
	g["unterarm_r"] = V(-1.0 - 0.5 * a + 0.5 * offen)
	g["arm_l"] = V(-0.1 - 0.35 * b, -0.3, 0.1 + 0.35 * offen)
	g["unterarm_l"] = V(-0.4 - 0.6 * b + 0.2 * offen)
	g["hand_r"] = V(0, 0, 0.3 * a)
	g["kopf"] = V(0.08 * sin(t * 3.1), 0.12 * sin(t * 0.7), 0.05 * sin(t * 0.9))
	g["rumpf"] = V(0.03 + 0.03 * a, 0.06 * sin(t * 0.5), 0)
	var gewicht := smoothstep(-0.5, 0.5, sin(t * 0.2))
	g["unterschenkel_l"] = V(0.15 * gewicht)
	g["unterschenkel_r"] = V(0.15 * (1.0 - gewicht))
	return g


func _schlafen() -> Dictionary:
	# auf dem Rücken liegen: Füße am Standort, Kopf nach hinten (−z); leichtes Atmen
	var g := _grund()
	var atem := sin(_zeit * 0.9)
	g["k_rot"] = V(-PI / 2)
	g["k_pos"] = V(0, 0.2, 0.0)
	g["arm_l"] = V(0.0, 0, 0.15)
	g["arm_r"] = V(0.0, 0, -0.15)
	g["unterarm_l"] = V(-0.5)
	g["unterarm_r"] = V(-0.3)
	g["bein_l"] = V(-0.15, 0, 0.05)
	g["unterschenkel_l"] = V(0.3)
	g["bein_r"] = V(0, 0, -0.05)
	g["rumpf"] = V(0.015 * atem)
	g["kopf"] = V(0.1, 0.3 if eigen % 2 == 0 else -0.3, 0)
	return g


func _spielen() -> Dictionary:
	# im kleinen Kreis rennen und hüpfen, mit den Armen rudern; ab und zu stehen bleiben
	var g := _grund()
	var lauf := smoothstep(-0.3, 0.3, sin(_zeit * 0.45))
	var t := _zeit * 1.6
	var p := _zeit * 9.0
	var s := sin(p) * lauf
	var c := cos(p)
	g["k_pos"] = V(cos(t) * 0.4, absf(sin(p)) * 0.07 * lauf, sin(t) * 0.4) / _modell_mass
	g["k_rot"] = V(0, lerp_angle(0.0, atan2(-sin(t), cos(t)), lauf), 0)
	g["bein_l"] = V(-s * 0.7)
	g["bein_r"] = V(s * 0.7)
	g["unterschenkel_l"] = V((0.2 + 0.9 * maxf(c, 0.0)) * lauf)
	g["unterschenkel_r"] = V((0.2 + 0.9 * maxf(-c, 0.0)) * lauf)
	var winken := sin(_zeit * 6.0)
	g["arm_l"] = V(s * 0.6 - (1.0 - lauf) * 0.3, 0, 0.25 + 0.5 * (1.0 - lauf) * (0.5 + 0.5 * winken))
	g["arm_r"] = V(-s * 0.6 - (1.0 - lauf) * 0.3, 0, -0.25 - 0.5 * (1.0 - lauf) * (0.5 - 0.5 * winken))
	g["unterarm_l"] = V(-0.6 * lauf - 0.2)
	g["unterarm_r"] = V(-0.6 * lauf - 0.2)
	g["kopf"] = V(0.05, sin(_zeit * 1.3) * 0.3, 0)
	g["rumpf"] = V(0.1 * lauf)
	return g


func _holzen() -> Dictionary:
	# Scheit spalten mit der Axt in der rechten Hand: die linke legt das Scheit zurecht und zieht
	# sich zurück, dann weit ausholen und kräftig auf den Hackklotz schlagen, kurz verschnaufen.
	var g := _grund()
	g["bein_l"] = V(-0.3, 0, 0.06)
	g["unterschenkel_l"] = V(0.3)
	g["bein_r"] = V(0.18, 0, -0.06)
	g["unterschenkel_r"] = V(0.12)
	var unten := {"rumpf": V(0.42, -0.05, 0), "arm_r": V(-0.55, 0, -0.05), "unterarm_r": V(-0.25),
		"hand_r": V(-0.15), "arm_l": V(-0.25, 0, 0.4), "unterarm_l": V(-0.7), "kopf": V(0.35)}
	var schluessel := [
		[0.0, unten],
		[0.16, {"rumpf": V(0.3), "arm_r": V(-0.3, 0, -0.12), "unterarm_r": V(-0.4), "hand_r": V(0.05),
			"arm_l": V(-0.3, 0, 0.35), "unterarm_l": V(-0.8), "kopf": V(0.3)}],
		[0.32, {"rumpf": V(0.38), "arm_r": V(-0.3, 0, -0.12), "unterarm_r": V(-0.35), "hand_r": V(0.1),
			"arm_l": V(-0.95, 0, 0.05), "unterarm_l": V(-0.25), "kopf": V(0.4)}],
		[0.46, {"rumpf": V(0.36), "arm_r": V(-0.3, 0, -0.12), "unterarm_r": V(-0.35), "hand_r": V(0.1),
			"arm_l": V(-0.9, 0, 0.05), "unterarm_l": V(-0.3), "kopf": V(0.4)}],
		[0.56, {"rumpf": V(0.2), "arm_r": V(-1.2, 0, -0.15), "unterarm_r": V(-0.9), "hand_r": V(-0.5),
			"arm_l": V(-0.2, 0, 0.45), "unterarm_l": V(-1.0), "kopf": V(0.25)}],
		[0.8, {"rumpf": V(0.0, 0.25, 0), "arm_r": V(-2.75, 0, -0.2), "unterarm_r": V(-1.5), "hand_r": V(-0.3),
			"arm_l": V(-0.6, 0, 0.35), "unterarm_l": V(-1.1), "kopf": V(0.12)}],
		[0.86, {"rumpf": V(0.0, 0.27, 0), "arm_r": V(-2.8, 0, -0.2), "unterarm_r": V(-1.6), "hand_r": V(-0.25),
			"arm_l": V(-0.55, 0, 0.38), "unterarm_l": V(-1.1), "kopf": V(0.15)}],
		[0.92, unten],
	]
	return _kurve(g, schluessel, _phase(1.9))


func _steine() -> Dictionary:
	# kniend am Stein: links den Meißel ansetzen, rechts mit dem Hammer draufschlagen
	var g := _grund()
	g["bein_l"] = V(-1.45, 0, 0.12)
	g["unterschenkel_l"] = V(1.45)
	g["bein_r"] = V(0.1, 0, -0.08)
	g["unterschenkel_r"] = V(1.55)
	g["k_pos"] = V(0, -0.36, 0)
	g["arm_l"] = V(-0.75, -0.3, -0.05)
	g["unterarm_l"] = V(-0.55)
	g["hand_l"] = V(0.9)
	var oben := {"rumpf": V(0.3, 0.12), "arm_r": V(-1.9, 0, -0.1), "unterarm_r": V(-1.5), "hand_r": V(0.1),
		"kopf": V(0.45)}
	var schlag := {"rumpf": V(0.42), "arm_r": V(-0.75, 0, 0.12), "unterarm_r": V(-0.75), "hand_r": V(0.75),
		"kopf": V(0.5)}
	var schluessel := [[0.0, schlag], [0.12, schlag], [0.5, oben], [0.6, oben], [0.72, schlag]]
	var t := _phase(0.85)
	var aus := _kurve(g, schluessel, t)
	# nach jedem vierten Schlag kurz innehalten und den Stein ansehen
	if fposmod(_zeit * _takt / 0.85, 5.0) >= 4.0:
		aus = g.duplicate()
		aus.merge({"rumpf": V(0.35, -0.15), "arm_r": V(-0.4, 0, -0.05), "unterarm_r": V(-0.8),
			"hand_r": V(0.3), "kopf": V(0.55, -0.3)}, true)
	return aus


func _haemmern(werkbank: bool) -> Dictionary:
	# Bauen: Nagel mit links halten, mit rechts in kurzen Schlägen draufhauen, dann Pause.
	# Werkstatt: dasselbe tiefer, auf dem Amboss.
	var g := _grund()
	var h := 0.5 if werkbank else 0.0
	g["bein_l"] = V(-0.15, 0, 0.05)
	g["unterschenkel_l"] = V(0.12)
	g["bein_r"] = V(0.1, 0, -0.05)
	g["rumpf"] = V(0.15 + h * 0.4)
	g["arm_l"] = V(-1.0 + h, -0.4, -0.1)
	g["unterarm_l"] = V(-0.9 + h * 0.4)
	g["hand_l"] = V(-0.4)
	g["kopf"] = V(0.15 + h * 0.4)
	var oben := {"arm_r": V(-1.55 + h, 0, -0.15), "unterarm_r": V(-1.55), "hand_r": V(-0.7)}
	var schlag := {"arm_r": V(-1.1 + h, 0, -0.05), "unterarm_r": V(-1.0), "hand_r": V(-1.4)}
	var t := _phase(3.2)
	var schluessel := [[0.0, schlag]]
	for i in 4:  # vier Schläge, dann ein Moment Pause
		var a := i * 0.16
		schluessel.append([a + 0.03, schlag])
		schluessel.append([a + 0.1, oben])
		schluessel.append([a + 0.15, schlag])
	schluessel.append([0.7, schlag])
	schluessel.append([0.78, {"arm_r": V(-0.4, 0, -0.1), "unterarm_r": V(-0.8), "hand_r": V(-0.9)}])
	schluessel.append([0.95, {"arm_r": V(-0.5, 0, -0.1), "unterarm_r": V(-0.9), "hand_r": V(-1.0)}])
	var aus := _kurve(g, schluessel, t)
	if t > 0.7:
		aus["kopf"] = V(0.05, 0.25 * sin((t - 0.7) * 12.0), 0)
	return aus


func _saeen() -> Dictionary:
	# rechts in den Saatbeutel an der linken Hüfte greifen, dann im weiten Bogen zur Seite werfen
	var g := _grund()
	var greifen := {"rumpf": V(0.12, 0.25, 0), "arm_r": V(-0.35, 0.4, 0.35), "unterarm_r": V(-1.35),
		"hand_r": V(0), "kopf": V(0.3, 0.3)}
	var werfen := {"rumpf": V(0.05, -0.3, 0), "arm_r": V(-1.25, 0, -0.95), "unterarm_r": V(-0.15),
		"hand_r": V(0, 0, -0.4), "kopf": V(0.05, -0.4)}
	var schluessel := [[0.0, greifen], [0.25, greifen], [0.55, werfen], [0.7, werfen]]
	var aus := _kurve(g, schluessel, _phase(2.2))
	aus["arm_l"] = V(0.05, 0, 0.2)
	aus["unterarm_l"] = V(-0.4)
	var schritt := sin(_zeit * _takt * TAU / 2.2)
	aus["bein_l"] = V(-0.12 * schritt)
	aus["bein_r"] = V(0.12 * schritt)
	aus["unterschenkel_l"] = V(0.1 + 0.1 * maxf(schritt, 0.0))
	aus["unterschenkel_r"] = V(0.1 + 0.1 * maxf(-schritt, 0.0))
	return aus


func _ernten() -> Dictionary:
	# gebückt: links die Halme fassen, rechts mit der Sichel darunter durchziehen, Bündel ablegen
	var g := _grund()
	g["bein_l"] = V(-0.55, 0, 0.1)
	g["unterschenkel_l"] = V(0.75)
	g["bein_r"] = V(-0.2, 0, -0.1)
	g["unterschenkel_r"] = V(0.6)
	g["k_pos"] = V(0, -0.1, 0)
	var fassen := {"rumpf": V(0.85, 0.1), "arm_l": V(-0.45, 0, -0.1), "unterarm_l": V(-0.15),
		"arm_r": V(-0.15, 0, 0.15), "unterarm_r": V(-0.5), "hand_r": V(-0.9), "kopf": V(0.35)}
	var schneiden := {"rumpf": V(0.85, -0.15), "arm_l": V(-0.35, 0, 0.0), "unterarm_l": V(-0.3),
		"arm_r": V(-0.5, 0, -0.5), "unterarm_r": V(-0.1), "hand_r": V(-1.2, 0, 0.3), "kopf": V(0.3)}
	var ablegen := {"rumpf": V(0.7, 0.35), "arm_l": V(-0.25, 0, 0.55), "unterarm_l": V(-0.3),
		"arm_r": V(-0.2, 0, -0.15), "unterarm_r": V(-0.5), "hand_r": V(-0.9), "kopf": V(0.25, 0.4)}
	var schluessel := [[0.0, fassen], [0.2, fassen], [0.38, schneiden], [0.5, schneiden], [0.72, ablegen],
		[0.86, ablegen]]
	return _kurve(g, schluessel, _phase(2.4))


func _sammeln() -> Dictionary:
	# auf beiden Knien: abwechselnd mit einer Hand vom Boden aufheben und in den Korb links legen
	var g := _grund()
	g["bein_l"] = V(-0.15, 0, 0.08)
	g["unterschenkel_l"] = V(1.62)
	g["bein_r"] = V(-0.1, 0, -0.08)
	g["unterschenkel_r"] = V(1.58)
	g["k_pos"] = V(0, -0.38, -0.05)
	g["rumpf"] = V(0.5)
	var greifen_r := {"arm_r": V(-0.45, 0, 0.1), "unterarm_r": V(-0.1), "arm_l": V(-0.3, 0, 0.3),
		"unterarm_l": V(-0.6), "kopf": V(0.4, -0.15), "rumpf": V(0.6, -0.1)}
	var korb_r := {"arm_r": V(-0.35, 0, 0.75), "unterarm_r": V(-0.4), "arm_l": V(-0.3, 0, 0.3),
		"unterarm_l": V(-0.6), "kopf": V(0.3, 0.5), "rumpf": V(0.45, 0.35)}
	var greifen_l := {"arm_l": V(-0.45, 0, -0.05), "unterarm_l": V(-0.1), "arm_r": V(-0.3, 0, -0.2),
		"unterarm_r": V(-0.6), "kopf": V(0.4, 0.1), "rumpf": V(0.6, 0.05)}
	var korb_l := {"arm_l": V(-0.3, 0, 0.8), "unterarm_l": V(-0.3), "arm_r": V(-0.3, 0, -0.2),
		"unterarm_r": V(-0.6), "kopf": V(0.3, 0.55), "rumpf": V(0.45, 0.35)}
	var schluessel := [[0.0, greifen_r], [0.12, greifen_r], [0.3, korb_r], [0.4, korb_r],
		[0.55, greifen_l], [0.67, greifen_l], [0.85, korb_l], [0.93, korb_l]]
	return _kurve(g, schluessel, _phase(3.4))


func _einbrechen() -> Dictionary:
	# an der Tür rütteln und stemmen, immer wieder über die Schulter schauen
	var g := _grund()
	g["bein_l"] = V(-0.35, 0, 0.08)
	g["unterschenkel_l"] = V(0.35)
	g["bein_r"] = V(0.3, 0, -0.08)
	g["unterschenkel_r"] = V(0.1)
	var t := _zeit * _takt
	var ruck := pow(maxf(sin(t * 7.0), 0.0), 4.0) * smoothstep(-0.2, 0.4, sin(t * 0.9))
	var umschauen := smoothstep(0.7, 0.95, sin(t * 0.55 + float(eigen)))
	g["rumpf"] = V(0.25 - 0.1 * ruck - 0.15 * umschauen, -0.5 * umschauen, 0)
	g["arm_l"] = V(-1.35 + 0.15 * ruck + 0.9 * umschauen, 0, 0.0)
	g["arm_r"] = V(-1.3 + 0.15 * ruck + 0.6 * umschauen, 0, 0.0)
	g["unterarm_l"] = V(-0.55 + 0.2 * ruck - 0.3 * umschauen)
	g["unterarm_r"] = V(-0.6 + 0.2 * ruck - 0.3 * umschauen)
	g["kopf"] = V(0.1, -1.0 * umschauen, 0)
	g["k_pos"] = V(0, 0, -0.03 * ruck)
	return g


func _trinken() -> Dictionary:
	# Becher heben, den Kopf in den Nacken, trinken, absetzen; dazwischen stehen und schauen
	var g := _stehen(0)
	var unten := {"arm_r": V(-0.3, 0, -0.1), "unterarm_r": V(-1.2), "hand_r": V(-0.2), "kopf": V(0.05)}
	var oben := {"arm_r": V(-1.2, -0.3, 0.3), "unterarm_r": V(-2.0), "hand_r": V(-0.6), "kopf": V(-0.3)}
	var schluessel := [[0.0, unten], [0.45, unten], [0.58, oben], [0.8, oben], [0.92, unten]]
	return _kurve(g, schluessel, _phase(4.5))


func _essen() -> Dictionary:
	# Brot in der rechten Hand, abbeißen, kauen (Kopf nickt leicht)
	var g := _stehen(0)
	g["arm_l"] = V(-0.4, -0.5, 0.1)
	g["unterarm_l"] = V(-1.2)
	var unten := {"arm_r": V(-0.45, 0.3, -0.05), "unterarm_r": V(-1.35), "kopf": V(0.15)}
	var mund := {"arm_r": V(-1.15, -0.3, 0.3), "unterarm_r": V(-2.0), "kopf": V(-0.05)}
	var schluessel := [[0.0, unten], [0.5, unten], [0.62, mund], [0.72, mund], [0.85, unten]]
	var t := _phase(3.0)
	var aus := _kurve(g, schluessel, t)
	aus["kopf"] = aus["kopf"] + V(0.04 * sin(_zeit * 9.0) * (1.0 if t < 0.5 else 0.0))
	return aus
