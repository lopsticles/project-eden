class_name Gebaeude
extends Node3D
## Ein Gebäude aus dem Baukasten (blender/baukasten/baukasten.py), zusammengesetzt aus
## Art, Grundfläche in Feldern, Türseite und Baufortschritt.
##
## - `art`: "haus" (Fenster, Tür, Schornstein), "scheune" (Tor, keine Fenster), "unterstand"
##   (Pfosten und Dach). Andere Arten werden wie ein Haus gezeigt (siehe `ARTEN`).
## - `breite` × `tiefe_felder`: Grundfläche in Kartenfeldern, `breite` entlang Karten-x, `tiefe_felder`
##   entlang Karten-y.
## - `tuer`: "n" | "o" | "s" | "w" – auf dieser Seite liegt die Vorderwand mit Tür/Tor.
## - `fortschritt` 0…1: Sockel → Fachwerk (Rohbau) → Putz → Giebel → Dach → Schornstein.
##   Unter 1 liegen Balken und Steine daneben.
## Der Knoten steht in der Mitte der Grundfläche auf dem Boden.
##
## Teile im Baukasten (Blender-Lage, z oben): Wand entlang x, Außenseite y = 0, Dicke nach +y.
## glTF dreht beim Export: Blender (x, y, z) → Godot (x, z, −y); Drehungen um die Hochachse
## bleiben gleich. Darum rechnet `_setze` in Blender-Koordinaten.

const BAUKASTEN := "res://modelle/baukasten/baukasten.glb"
const W := 2.5  # Wandteil = 1 Feld
const P := 0.26  # Eckpfosten
const H := 2.6  # Wandhöhe
const SOCKEL := 0.4
const MAX_LAENGE := 4  # größte Dächer im Baukasten
const MAX_TIEFE := 3
const ARTEN := {
	"haus": "haus", "wohnhaus": "haus", "hütte": "haus", "huette": "haus", "werkstatt": "haus", "schmiede": "haus",
	"scheune": "scheune", "lager": "scheune", "speicher": "scheune", "stall": "scheune",
	"unterstand": "unterstand", "schuppen": "unterstand", "dach": "unterstand",
}

var art := "haus"
var breite := 2
var tiefe_felder := 2
var tuer := "s"
var fortschritt := 1.0
var muster := 0  # Zufall für die Fassade (z. B. Ort-ID), damit Häuser nicht gleich aussehen
## Nach `aufbauen`: halbe Ausdehnung im eigenen Rahmen (x quer zur Tür, z von hinten zur Tür).
## Die Vorderwand mit der Tür liegt bei z = +halbe_tiefe – daneben kann man Dinge abstellen.
var halbe_breite := 0.0
var halbe_tiefe := 0.0

static var _teile := {}

var _koerper: Node3D
var _schritte: Array = []  # [{"ab": float, "bis": float, "knoten": Node3D}]


## Teile des Baukastens nach Namen (einmal geladen).
static func teile() -> Dictionary:
	if not _teile.is_empty():
		return _teile
	var szene: Node = load(BAUKASTEN).instantiate()
	var stapel: Array[Node] = [szene]
	while not stapel.is_empty():
		var k: Node = stapel.pop_back()
		stapel.append_array(k.get_children())
		if k is MeshInstance3D:
			var m: Mesh = (k as MeshInstance3D).mesh
			for i in m.get_surface_count():
				Modelle.struktur_nach_name(m.surface_get_material(i) as BaseMaterial3D)
			_teile[String(k.name)] = m
	szene.free()
	return _teile


## Neu zusammensetzen (nach Änderung von Art, Größe oder Tür).
func aufbauen() -> void:
	if _koerper:
		_koerper.queue_free()
	_schritte.clear()
	_koerper = Node3D.new()
	add_child(_koerper)
	var drehen := tuer in ["o", "w"]
	var n := maxi(1, tiefe_felder if drehen else breite)  # Felder an der Vorderwand
	var m := maxi(1, breite if drehen else tiefe_felder)  # Felder in die Tiefe
	var lx := n * W + 2 * P
	var ly := m * W + 2 * P
	halbe_breite = lx / 2.0
	halbe_tiefe = ly / 2.0
	# Mitte der Grundfläche auf den Ursprung; Vorderwand zeigt nach +z (Süden), dann drehen
	_koerper.position = Vector3(-lx / 2.0, 0, ly / 2.0)
	rotation.y = {"s": 0.0, "o": PI / 2, "n": PI, "w": -PI / 2}.get(tuer, 0.0)
	match ARTEN.get(art, "haus"):
		"unterstand":
			_unterstand(n, m, lx, ly)
		"scheune":
			_kasten(n, m, lx, ly, false)
		_:
			_kasten(n, m, lx, ly, true)
	_baustelle(lx, ly)
	if art in ["werkstatt", "schmiede"]:
		_werkbank(lx)
	setze_fortschritt(fortschritt)


## Nur Sichtbarkeit nach dem Baufortschritt – billig, kann jeden Takt aufgerufen werden.
func setze_fortschritt(f: float) -> void:
	fortschritt = clampf(f, 0.0, 1.0)
	for s in _schritte:
		s["knoten"].visible = fortschritt >= s["ab"] and fortschritt < s["bis"]


func _setze(name: String, bx: float, by: float, bz: float, grad := 0.0, ab := 0.0, bis := 2.0) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = teile().get(name)
	mi.position = Vector3(bx, bz, -by)
	mi.rotation.y = deg_to_rad(grad)
	_koerper.add_child(mi)
	_schritte.append({"ab": ab, "bis": bis, "knoten": mi})
	return mi


## Plätze für Wandteile rundum, in Bauordnung: vorne, rechts, hinten, links.
## [x, y, Drehung, Seite, Index]
func _plaetze(n: int, m: int, lx: float, ly: float) -> Array:
	var p: Array = []
	for i in n:
		p.append([P + i * W, 0.0, 0.0, "vorne", i])
	for j in m:
		p.append([lx, P + j * W, 90.0, "rechts", j])
	for i in n:
		p.append([P + (i + 1) * W, ly, 180.0, "hinten", i])
	for j in m:
		p.append([0.0, P + (j + 1) * W, -90.0, "links", j])
	return p


func _ecken(lx: float, ly: float) -> Array:
	return [[0.0, 0.0, 0.0], [lx, 0.0, 90.0], [lx, ly, 180.0], [0.0, ly, -90.0]]


func _wandart(seite: String, index: int, n: int, fenster: bool) -> String:
	if seite == "vorne" and index == n / 2:
		return "wand_tuer" if fenster else "wand_tor"
	if not fenster:
		return "wand"
	if seite == "rechts" and index == 0:
		return "wand"  # davor steht der Schornstein
	# Fenster und glatte Wand im Wechsel, je Haus etwas anders
	return "wand_fenster" if (index + muster + seite.length()) % 2 == 0 else "wand"


func _kasten(n: int, m: int, lx: float, ly: float, haus: bool) -> void:
	# Sockel: Steine reihum (0 → 0,15), dann der Mörtelkern
	var plaetze := _plaetze(n, m, lx, ly)
	var anzahl := plaetze.size() + 4
	var k := 0
	for e in _ecken(lx, ly):
		_setze("sockel_ecke", e[0], e[1], 0.0, e[2], 0.15 * k / anzahl)
		k += 1
	for p in plaetze:
		_setze("sockel", p[0], p[1], 0.0, p[2], 0.15 * k / anzahl)
		k += 1
	var kern := _setze("sockel_kern", 0.1, 0.1, 0.0, 0.0, 0.15)
	kern.scale = Vector3(lx - 0.2, SOCKEL - 0.02, ly - 0.2)
	# Eckpfosten, dann Fachwerk reihum (0,15 → 0,45), Putz reihum (0,45 → 0,7)
	for e in [[0.0, 0.0], [lx - P, 0.0], [0.0, ly - P], [lx - P, ly - P]]:
		_setze("pfosten", e[0], e[1], SOCKEL, 0.0, 0.15)
	for i in plaetze.size():
		var p: Array = plaetze[i]
		var teil := _wandart(p[3], p[4], n, haus)
		var roh := 0.15 + 0.3 * float(i + 1) / plaetze.size()
		var putz := 0.45 + 0.25 * float(i + 1) / plaetze.size()
		_setze(teil + "_r", p[0], p[1], SOCKEL, p[2], roh, putz)
		_setze(teil, p[0], p[1], SOCKEL, p[2], putz)
	# Giebel, Dach (bei Übergröße das größte Dach gestreckt), Schornstein
	var tiefe := mini(m, MAX_TIEFE)
	var sy := ly / (tiefe * W + 2 * P)
	var giebel_hinten := _setze("giebel_%d" % tiefe, 0.0, ly, SOCKEL + H, -90.0, 0.75)
	var giebel_vorne := _setze("giebel_%d" % tiefe, lx, 0.0, SOCKEL + H, 90.0, 0.75)
	giebel_hinten.scale.x = sy
	giebel_vorne.scale.x = sy
	_dach(n, m, lx, ly, SOCKEL + H, 0.85)
	if haus:
		_setze("schornstein_%d" % tiefe, lx, P + W / 2.0, 0.0, 90.0, 0.95)


func _unterstand(n: int, m: int, lx: float, ly: float) -> void:
	# Pfosten an den Ecken und an jeder Feldgrenze der Längsseiten, höher als eine Wand: kein Sockel
	var hoch := H + SOCKEL
	var orte: Array = []
	for i in n + 1:
		var x := clampf(i * W, 0.0, lx - P) if i < n else lx - P
		orte.append([x, 0.0])
		orte.append([x, ly - P])
	for i in orte.size():
		var pfosten := _setze("pfosten", orte[i][0], orte[i][1], 0.0, 0.0, 0.3 * float(i + 1) / orte.size())
		pfosten.scale.y = hoch / H
	for i in n:  # Pfette auf den Pfosten
		for y in [0.0, ly - P]:
			var pfette := _setze("pfosten", P + i * W, y, hoch - 0.2, 0.0, 0.4)
			pfette.rotation.z = -PI / 2
			pfette.scale.y = (W + 0.02) / H
			pfette.position.y += P
	_dach(n, m, lx, ly, hoch, 0.7)


func _dach(n: int, m: int, lx: float, ly: float, z: float, ab: float) -> void:
	var laenge := mini(n, MAX_LAENGE)
	var tiefe := mini(m, MAX_TIEFE)
	var dach := _setze("dach_%dx%d" % [laenge, tiefe], 0.0, 0.0, z, 0.0, ab)
	# Blender-x bleibt Godot-x, Blender-y wird Godot-z
	dach.scale = Vector3(lx / (laenge * W + 2 * P), 1.0, ly / (tiefe * W + 2 * P))


func _baustelle(lx: float, ly: float) -> void:
	# Material liegt vorne links neben dem Bau, solange gebaut wird
	_setze("balken_stapel", -1.6, 0.6, 0.0, 90.0, 0.0, 1.0)
	_setze("stein_haufen", -1.4, ly * 0.7, 0.0, 0.0, 0.0, 0.7)


func _werkbank(lx: float) -> void:
	# Werkbank und Amboss vor der Vorderwand, rechts der Tür – erst am fertigen Bau
	var holz := Modelle.farbe(Color(0.45, 0.3, 0.18), 0.95, "holz", 1.0)
	var eisen := Modelle.farbe(Color(0.22, 0.22, 0.24), 0.5, "eisen", 2.0)
	var bank := Node3D.new()
	bank.position = Vector3(lx - 1.6, 0, 0.9)  # Godot-Lage im Körper: +z = vor der Vorderwand
	_koerper.add_child(bank)
	_schritte.append({"ab": 1.0, "bis": 2.0, "knoten": bank})
	for teil in [[Vector3(1.6, 0.1, 0.7), Vector3(0, 0.85, 0), holz],
			[Vector3(0.1, 0.8, 0.6), Vector3(-0.7, 0.4, 0), holz], [Vector3(0.1, 0.8, 0.6), Vector3(0.7, 0.4, 0), holz],
			[Vector3(0.35, 0.5, 0.35), Vector3(0.2, 0.25, 1.1), holz], [Vector3(0.5, 0.2, 0.25), Vector3(0.2, 0.6, 1.1), eisen],
			[Vector3(0.3, 0.06, 0.08), Vector3(0.3, 0.93, 0.1), eisen]]:
		var mi := MeshInstance3D.new()
		var box := BoxMesh.new()
		box.size = teil[0]
		mi.mesh = box
		mi.position = teil[1]
		mi.material_override = teil[2]
		bank.add_child(mi)


var _licht: OmniLight3D


## Warmer Schein vor der Tür (nachts, wenn jemand darin schläft) – wie Licht aus Tür und Fenster.
func setze_licht(staerke: float) -> void:
	if staerke <= 0.01 and _licht == null:
		return
	if _licht == null:
		_licht = OmniLight3D.new()
		_licht.light_color = Color(1.0, 0.62, 0.3)
		_licht.omni_range = 5.0
		_licht.omni_attenuation = 1.6
		_licht.position = Vector3(0, SOCKEL + 1.8, halbe_tiefe + 0.9)
		add_child(_licht)
	_licht.light_energy = 1.6 * staerke
	_licht.visible = staerke > 0.01 and fortschritt >= 1.0
