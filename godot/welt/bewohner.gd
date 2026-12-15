extends Node3D
## Bewohner aus dem Live-Takt als Gliederpuppen (gemeinsam/figur.gd), Verstorbene als Gräber.
## Phase 8: Kinder werden nach `alter` (Lebensjahre) kleiner gezeichnet, mit größerem Kopf;
## wer 14 wird oder alt, bekommt ein anderes Modell. Kleinkinder (unter 6) stehen in der
## Simulation genau auf Mutter oder Vater – die Ansicht setzt sie daneben.

const FigurSkript := preload("res://gemeinsam/figur.gd")
const FELD := 2.5
const SPRUNG_FELDER := 12.0  # weiter springt niemand zu Fuß → versetzen statt gleiten
const KIND_BIS := 14  # darunter Kindermodell
const KLEINKIND_BIS := 6  # darunter bei Mutter oder Vater
const ERWACHSEN := 1.72  # Meter, Modellgröße 1,0
const KIND_MODELL := 0.62  # Kindermodelle sind so groß gebaut (blender/figuren)
# Körpergröße in Metern nach Lebensjahren (grob nach Wachstumskurven)
const WACHSTUM := [[0, 0.55], [1, 0.75], [3, 0.95], [6, 1.16], [10, 1.38], [14, 1.6], [18, 1.72]]

var gelaende: Node3D  # für Orte (Lagerfeuer, Ziele)
var figuren := {}  # id → Figur
var daten := {}  # id → letzter Datensatz aus dem Takt
var _graeber := {}
var _marken := {}  # id → Label3D über dem Kopf, auch durch Bäume und Dächer sichtbar
var _markiert := -1
var versammlung_redner := {}  # id → true, solange er auf einer Versammlung spricht (sprechblasen.gd)
var _rang := {}  # id → [Platz, Anzahl] unter allen, die gerade am selben Ort dasselbe tun
var _werkstuecke := {}  # id → Node3D (Hackklotz mit Scheit oder Stein vor dem Arbeitenden)


## `liste`: bewohner[] aus "hallo"/"takt"; `dauer`: Zeit bis zum nächsten erwarteten Takt.
func aktualisieren(liste: Array, dauer: float) -> void:
	_raenge(liste)
	for b in liste:  # zuerst alle Daten, damit Kinder das Aussehen ihrer Eltern finden
		daten[int(b["id"])] = b
	for b in liste:
		var id := int(b["id"])
		if not b.get("lebendig", true):
			_verstorben(id, b)
			continue
		var f: Node3D = figuren.get(id)
		if f != null and f.modell != _modell(id, b):
			# erwachsen oder alt geworden: neues Modell an derselben Stelle
			var war := f.position
			var dreh := f.rotation.y
			f.queue_free()
			f = _figur_anlegen(id, b)
			f.fahre_zu(war, 0.0, true)
			f.rotation.y = dreh
		var neu := f == null
		if neu:
			f = _figur_anlegen(id, b)
		_gestalt(f, b)
		var taetigkeit := String(b.get("taetigkeit", "frei"))
		var ziel = b.get("ziel")
		var ort := _anzeigeort(id, b, taetigkeit, ziel)
		var sprung := neu or f.position.distance_to(ort) > SPRUNG_FELDER * FELD
		f.fahre_zu(ort, dauer, sprung)
		_haltung(f, id, taetigkeit, ziel, ort)
		_werkstueck(id, taetigkeit, ziel, ort)
		# Wer im Gebäude schläft (Ziel = Hütte/Haus, er steht an der Tür), ist drinnen
		f.visible = not (taetigkeit in ["schlafen", "ruhen"] and _ort_von(ziel).get("gebaeude", false))
	_gespraechspaare(dauer)
	_kleinkinder(dauer)


static func alter_von(b: Dictionary) -> float:
	return float(b.get("alter", 30))


## Körpergröße in Metern für ein Alter (Lebensjahre).
static func koerpergroesse(alter: float) -> float:
	for i in range(1, WACHSTUM.size()):
		if alter <= WACHSTUM[i][0]:
			var a: Array = WACHSTUM[i - 1]
			var z: Array = WACHSTUM[i]
			return lerpf(a[1], z[1], (alter - a[0]) / float(z[0] - a[0]))
	return ERWACHSEN


func _gestalt(f: Node3D, b: Dictionary) -> void:
	var alter := alter_von(b)
	var basis := KIND_MODELL if alter < KIND_BIS else 1.0
	var a := aussehen(int(b.get("id", -1)), b)
	# die eigene Größe wächst mit: Kinder werden so groß, wie sie als Erwachsene sein werden
	var eigen_groesse: float = lerpf(1.0, a["groesse"], clampf(alter / 18.0, 0.0, 1.0))
	f.groesse = koerpergroesse(maxf(alter, 0.0)) / (ERWACHSEN * basis) * eigen_groesse
	f.farben = a["farben"]
	f.alt = clampf((alter - 58.0) / 20.0, 0.0, 1.0)
	# kleine Kinder haben verhältnismäßig große Köpfe
	f.kopf = lerpf(1.45, 1.0, clampf(alter / float(KIND_BIS), 0.0, 1.0)) if alter < KIND_BIS else 1.0
	f.schwanger = bool(b.get("schwanger", false))


## Mutter oder Vater (wer lebt und zu sehen ist) – wie `bezugsperson` in kinder.py.
func bezugsperson(b: Dictionary) -> int:
	for e in b.get("eltern", []):
		if e != null and figuren.has(int(e)):
			return int(e)
	return -1


## Kleinkinder neben die Bezugsperson setzen: beim Spielen seitlich vor ihr, beim Schlafen
## parallel daneben; Geschwister abwechselnd links und rechts. Drinnen ist das Kind mit drinnen.
func _kleinkinder(dauer: float) -> void:
	var je_eltern := {}  # Bezugsperson → Anzahl schon gesetzter Kinder
	var ids := figuren.keys()
	ids.sort()
	for id in ids:
		var b: Dictionary = daten.get(id, {})
		if alter_von(b) >= KLEINKIND_BIS:
			continue
		var t := String(b.get("taetigkeit", ""))
		if t != "spielen" and t != "schlafen":
			continue
		var e := bezugsperson(b)
		if e < 0:
			continue
		# nur, wenn das Kind wirklich bei ihr steht (sonst gilt die Position aus der Simulation)
		if _simort(id).distance_to(_simort(e)) > 0.6 * FELD:
			continue
		var k: int = je_eltern.get(e, 0)
		je_eltern[e] = k + 1
		var el: Node3D = figuren[e]
		var f: Node3D = figuren[id]
		var w: float = el.blick if not is_nan(el.blick) else el.rotation.y
		var vorne := Vector3(sin(w), 0, cos(w))
		var seite := Vector3(cos(w), 0, -sin(w)) * (1.0 if k % 2 == 0 else -1.0)
		var reihe := 1.0 + floorf(k / 2.0)
		var ort: Vector3
		if t == "schlafen":
			ort = el.ziel_ort() + seite * 0.7 * reihe
			f.blick = w
		else:
			ort = el.ziel_ort() + seite * 1.1 * reihe + vorne * 0.9
			f.blick = NAN
		f.fahre_zu(ort, dauer, f.position.distance_to(ort) > SPRUNG_FELDER * FELD)
		f.visible = el.visible


## Wer `reden` hat, steht seinem nächsten Gesprächspartner gegenüber und schaut ihn an.
func _gespraechspaare(dauer: float) -> void:
	var redend: Array[int] = []
	for id in figuren:
		if String(daten.get(id, {}).get("taetigkeit", "")) == "reden":
			redend.append(id)
	var vergeben := {}
	for a in redend:
		if vergeben.has(a):
			continue
		var pa := _simort(a)
		var bester := -1
		var abstand := 4.0 * FELD  # Reichweite für ein Gespräch (großzügig)
		for b in redend:
			if b == a or vergeben.has(b):
				continue
			var d := pa.distance_to(_simort(b))
			if d < abstand:
				abstand = d
				bester = b
		if bester < 0:
			continue
		vergeben[a] = true
		vergeben[bester] = true
		var pb := _simort(bester)
		var mitte := (pa + pb) / 2.0
		var richtung := (pb - pa).normalized() if pa.distance_to(pb) > 0.01 else Vector3(cos(a), 0, sin(a))
		figuren[a].fahre_zu(mitte - richtung * 0.75, dauer)
		figuren[bester].fahre_zu(mitte + richtung * 0.75, dauer)
		figuren[a].blick = atan2(richtung.x, richtung.z)
		figuren[bester].blick = atan2(-richtung.x, -richtung.z)


func _simort(id: int) -> Vector3:
	var b: Dictionary = daten[id]
	return Vector3(float(b["x"]) * FELD, 0.0, float(b["y"]) * FELD)


# Modelle aus blender/figuren/figuren.py; Farben färbt aussehen() je Bewohner um
const MAENNER := ["bauer", "schmied", "alter", "holzfaeller", "hirte", "knecht", "zimmermann", "wirt", "greis"]
const FRAUEN := ["baeuerin", "magd", "alte", "weberin", "hirtin", "wirtin", "sammlerin", "kraeuterfrau"]
const JUNGEN := ["kind", "junge", "junge2"]
const MAEDCHEN := ["maedchen", "maedchen2", "maedchen3"]
const PALETTE := {
	"haut": [Color8(243, 205, 175), Color8(236, 190, 156), Color8(226, 175, 138), Color8(214, 160, 120),
		Color8(190, 136, 98), Color8(162, 110, 76), Color8(132, 88, 60), Color8(106, 70, 48)],
	"haar": [Color8(214, 176, 104), Color8(166, 124, 72), Color8(124, 84, 48), Color8(92, 58, 34),
		Color8(62, 42, 28), Color8(36, 28, 24), Color8(158, 72, 36), Color8(190, 112, 62)],
	"oberteil": [Color8(232, 220, 196), Color8(244, 240, 230), Color8(190, 140, 70), Color8(70, 96, 130),
		Color8(118, 148, 176), Color8(86, 112, 70), Color8(120, 124, 72), Color8(168, 62, 48),
		Color8(160, 92, 52), Color8(110, 74, 46), Color8(110, 108, 104), Color8(200, 170, 82),
		Color8(122, 44, 48), Color8(104, 86, 120)],
	"hose": [Color8(110, 74, 46), Color8(74, 50, 34), Color8(110, 108, 104), Color8(72, 70, 68),
		Color8(222, 210, 186), Color8(110, 114, 66), Color8(52, 64, 92), Color8(150, 112, 62)],
	"rock": [Color8(70, 96, 130), Color8(86, 112, 70), Color8(168, 62, 48), Color8(110, 74, 46),
		Color8(110, 108, 104), Color8(190, 140, 70), Color8(122, 44, 48), Color8(52, 64, 92),
		Color8(120, 124, 72), Color8(160, 92, 52)],
	"schuerze": [Color8(244, 240, 230), Color8(232, 220, 196), Color8(204, 202, 194), Color8(206, 214, 222)],
	"weste": [Color8(74, 50, 34), Color8(120, 78, 44), Color8(52, 72, 48), Color8(62, 60, 58),
		Color8(46, 58, 82), Color8(106, 40, 42)],
	"hut": [Color8(74, 50, 34), Color8(110, 108, 104), Color8(58, 80, 52), Color8(160, 58, 46),
		Color8(62, 80, 120), Color8(44, 40, 38), Color8(170, 126, 64)],
	"tuch": [Color8(244, 240, 230), Color8(232, 220, 196), Color8(184, 76, 62), Color8(170, 190, 210),
		Color8(222, 192, 112)],
}
const GRAU := [Color8(150, 144, 136), Color8(178, 174, 168), Color8(206, 202, 196), Color8(232, 230, 226)]

var _aussehen := {}  # id → {modell, farben, groesse}; bleibt, solange das Kind/Erwachsenen-Modell passt


func _modell(id: int, b: Dictionary) -> String:
	return aussehen(id, b)["modell"]


static func _wuerfel(id: int, salz: int) -> RandomNumberGenerator:
	var z := RandomNumberGenerator.new()
	z.seed = hash(id * 92821 + salz * 68917 + 7)
	return z


static func _waehle(z: RandomNumberGenerator, liste: Array, nicht: Array = []):
	for _versuch in 6:
		var w = liste[z.randi() % liste.size()]
		if not w in nicht:
			return w
	return liste[z.randi() % liste.size()]


## Aussehen eines Bewohners, fest aus der ID: Modell nach Geschlecht und Alter, Farben von Haut,
## Haar und Kleidung, Körpergröße. Kinder haben die Haut eines Elternteils (gemischt) und das Haar
## von Mutter oder Vater; ab 45 Lebensjahren wird das Haar grau.
func aussehen(id: int, b: Dictionary) -> Dictionary:
	var alter := alter_von(b)
	var kind := alter < KIND_BIS
	var frau := String(b.get("geschlecht", "m")) == "w"
	var grau := clampi(int((alter - 45.0) / 8.0), -1, GRAU.size() - 1)
	var alt_eintrag: Dictionary = _aussehen.get(id, {})
	if not alt_eintrag.is_empty() and alt_eintrag["kind"] == kind and alt_eintrag["grau"] == grau:
		return alt_eintrag
	var z := _wuerfel(id, 1 if kind else 2)
	var modell: String = _waehle(z, (MAEDCHEN if frau else JUNGEN) if kind else (FRAUEN if frau else MAENNER))
	var f := {}
	var zh := _wuerfel(id, 3)
	f["haut"] = _waehle(zh, PALETTE["haut"])
	f["haar"] = _waehle(zh, PALETTE["haar"])
	var eltern: Array = []
	for e in b.get("eltern", []):
		if e != null and daten.has(int(e)) and int(e) != id:
			eltern.append(aussehen(int(e), daten[int(e)]))
	if not eltern.is_empty():
		var ha: Color = eltern[0]["haut_basis"]
		var hb: Color = eltern[-1]["haut_basis"]
		f["haut"] = ha.lerp(hb, zh.randf())
		f["haar"] = eltern[zh.randi() % eltern.size()]["haar_basis"]
	var haut_basis: Color = f["haut"]
	var haar_basis: Color = f["haar"]
	if grau >= 0:
		f["haar"] = haar_basis.lerp(GRAU[grau], 0.55 + 0.15 * grau)
	f["oberteil"] = _waehle(z, PALETTE["oberteil"])
	f["hose"] = _waehle(z, PALETTE["hose"], [f["oberteil"]])
	f["rock"] = _waehle(z, PALETTE["rock"], [f["oberteil"]])
	f["schuerze"] = _waehle(z, PALETTE["schuerze"], [f["oberteil"]])
	f["weste"] = _waehle(z, PALETTE["weste"], [f["oberteil"], f["hose"]])
	f["hut"] = _waehle(z, PALETTE["hut"], [f["oberteil"]])
	f["tuch"] = _waehle(z, PALETTE["tuch"], [f["oberteil"]])
	# Erwachsene unterschiedlich groß (Frauen im Mittel etwas kleiner)
	var groesse := z.randf_range(0.97, 1.07) if not frau else z.randf_range(0.92, 1.02)
	var eintrag := {"modell": modell, "farben": f, "groesse": groesse, "kind": kind, "grau": grau,
		"haut_basis": haut_basis, "haar_basis": haar_basis}
	_aussehen[id] = eintrag
	return eintrag


func _figur_anlegen(id: int, b: Dictionary) -> Node3D:
	var f: Node3D = FigurSkript.new()
	f.modell = _modell(id, b)
	f.eigen = id
	f.farben = aussehen(id, b)["farben"]
	f.name = "Bewohner_%d" % id
	add_child(f)
	figuren[id] = f
	_marke_anlegen(id, f, String(b.get("name", "")))
	return f


## Kleines Dreieck über dem Kopf, das nie verdeckt wird – so findet man Bewohner auch im Wald.
## Als Bild gezeichnet (der Schrift fehlt „▼“). Der ausgewählte Bewohner bekommt eine kräftigere
## Farbe und seinen Namen darüber.
const MARKE := Color(1.0, 0.95, 0.78, 0.8)
const MARKE_AUSGEWAEHLT := Color(1.0, 0.75, 0.2, 1.0)
static var _dreieck: Texture2D

static func _dreieck_bild() -> Texture2D:
	if _dreieck == null:
		var groesse := 32
		var img := Image.create(groesse, groesse, false, Image.FORMAT_RGBA8)
		for y in groesse:
			var halb := 14.0 * (1.0 - y / 26.0)  # Spitze nach unten bei y = 26
			for x in groesse:
				var d := absf(x - 15.5)
				if halb <= 0.0 or d > halb:
					continue
				var rand := d > halb - 3.0 or y < 3
				img.set_pixel(x, y, Color(0.18, 0.12, 0.06, 0.9) if rand else Color.WHITE)
		_dreieck = ImageTexture.create_from_image(img)
	return _dreieck


func _marke_anlegen(id: int, f: Node3D, name: String) -> void:
	var m := Sprite3D.new()
	m.texture = _dreieck_bild()
	m.position = Vector3(0, 2.6, 0)
	m.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	m.no_depth_test = true
	m.fixed_size = true
	m.pixel_size = 0.0008
	m.shaded = false
	m.modulate = MARKE
	m.render_priority = 10
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR
	var schild := Label3D.new()  # Name, nur beim ausgewählten
	schild.text = name
	schild.position = Vector3(0, 0.5, 0)
	schild.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	schild.no_depth_test = true
	schild.fixed_size = true
	schild.pixel_size = 0.0009
	schild.font_size = 26
	schild.outline_size = 8
	schild.modulate = MARKE_AUSGEWAEHLT
	schild.outline_modulate = Color(0.15, 0.1, 0.05, 0.85)
	schild.render_priority = 11
	schild.outline_render_priority = 10
	schild.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM
	schild.visible = false
	m.add_child(schild)
	m.set_meta("schild", schild)
	f.add_child(m)
	_marken[id] = m


func markieren(id: int) -> void:
	for k in _marken:
		var m: Sprite3D = _marken[k]
		var an: bool = k == id
		m.modulate = MARKE_AUSGEWAEHLT if an else MARKE
		m.pixel_size = 0.0011 if an else 0.0008
		(m.get_meta("schild") as Label3D).visible = an
	_markiert = id


func _ort_von(ziel) -> Dictionary:
	if ziel == null or gelaende == null:
		return {}
	return gelaende.orte.get(int(ziel), {})


func _anzeigeort(id: int, b: Dictionary, taetigkeit: String, ziel) -> Vector3:
	var ort := Vector3(float(b["x"]) * FELD, 0.0, float(b["y"]) * FELD)
	var w := float(id) * 2.39996  # goldener Winkel: gleichmäßig verteilt
	var o := _ort_von(ziel)
	if taetigkeit in ["schlafen", "ruhen"] and o.get("art", "") == "schlafplatz":
		# Alle haben nachts dieselbe Koordinate (Mitte des Lagerfeuers) → im Kreis darum legen
		var ring := 3.6 + float(id % 3) * 0.9
		return o["pos"] + Vector3(cos(w) * ring, 0, sin(w) * ring)
	if taetigkeit == "versammlung" and not o.is_empty():
		# Versammlung: im Kreis um den Ort, alle schauen zur Mitte
		var kreis := 3.2 + float(id % 2) * 1.1
		return o["pos"] + Vector3(cos(w) * kreis, 0, sin(w) * kreis)
	var art := String(o.get("art", ""))
	if taetigkeit != "unterwegs" and art == "feld":
		return _auf_dem_feld(id, int(ziel))
	if taetigkeit in ARBEITSRING and art in ["holzplatz", "steinbruch"]:
		# jeder an seinem eigenen Platz im Kreis um den Arbeitsort, gleichmäßig verteilt
		var r: Array = _rang.get(id, [0, 1])
		var ring: Vector2 = ARBEITSRING[taetigkeit]
		if art == "steinbruch":
			ring += Vector2(1.0, 0.2)  # die Felsen in der Mitte sind groß
		var winkel := (float(r[0]) + 0.5) / float(r[1]) * TAU + (0.7 if art == "steinbruch" else 0.2)
		var radius := ring.x + float(r[0] % 2) * ring.y
		# nicht ins Wasser, aufs Feld oder an den Rand der Karte: weiterdrehen, bis der Boden passt
		var p: Vector3 = o["pos"] + Vector3(cos(winkel) * radius, 0, sin(winkel) * radius)
		for versuch in 12:
			if _begehbar(p):
				break
			winkel += TAU / 12.0
			p = o["pos"] + Vector3(cos(winkel) * radius, 0, sin(winkel) * radius)
		return _ausweichen(p, winkel)
	if taetigkeit == "trinken" and art == "brunnen":
		# am Brunnen: rundherum am Rand stehen, nicht im Schacht
		var rand := 1.7 + float(id % 3) * 0.45
		return o["pos"] + Vector3(cos(w) * rand, 0, sin(w) * rand)
	# Wer an einem Ort steht, steht nicht im selben Punkt wie die anderen
	var streu := 0.9 if taetigkeit != "unterwegs" else 0.3
	return _ausweichen(ort + Vector3(cos(w) * streu, 0, sin(w) * streu), w)


## Abstand vom Arbeitsort (innen, Zuschlag für jeden zweiten): Holz und Stein dicht dran,
## Sammeln weiter draußen im Wald.
const ARBEITSRING := {"holzen": Vector2(2.6, 1.0), "steine": Vector2(2.4, 1.0), "sammeln": Vector2(4.5, 2.0),
	"werkzeug": Vector2(2.4, 1.0)}


func _begehbar(p: Vector3) -> bool:
	if gelaende == null or not gelaende.has_method("zeichen"):
		return true
	return String(gelaende.zeichen(int(floor(p.x / FELD)), int(floor(p.z / FELD)))) in [".", "T", ":", "#", "^"]


## Wer tut gerade am selben Ort dasselbe? Platz nach ID – stabil, solange dieselben dort sind.
func _raenge(liste: Array) -> void:
	var gruppen := {}
	for b in liste:
		if not b.get("lebendig", true) or b.get("ziel") == null:
			continue
		var schluessel := "%s|%s" % [b.get("ziel"), b.get("taetigkeit", "")]
		if not gruppen.has(schluessel):
			gruppen[schluessel] = []
		gruppen[schluessel].append(int(b["id"]))
	_rang.clear()
	for k in gruppen:
		var ids: Array = gruppen[k]
		ids.sort()
		for i in ids.size():
			_rang[ids[i]] = [i, ids.size()]


## Auf dem Feld: über die Zellen des Feldes verteilt, jeder in seiner Reihe.
func _auf_dem_feld(id: int, feld: int) -> Vector3:
	var zellen: Array = gelaende.feldzellen(feld) if gelaende and gelaende.has_method("feldzellen") else []
	var o := _ort_von(feld)
	if zellen.is_empty():
		return o.get("pos", Vector3.ZERO)
	var sortiert := zellen.duplicate()
	sortiert.sort_custom(func(a, b): return a.y < b.y or (a.y == b.y and a.x < b.x))
	var r: Array = _rang.get(id, [0, 1])
	# gleichmäßig über das Feld: Platz i von n bekommt die Zelle bei (i + ½)/n der Liste,
	# leicht versetzt, damit nicht alle in einer Linie stehen
	var zelle: Vector2i = sortiert[clampi(int((float(r[0]) + 0.5) / float(r[1]) * sortiert.size()), 0, sortiert.size() - 1)]
	var versatz := Vector2(fposmod(id * 0.618, 1.0) - 0.5, fposmod(id * 0.382, 1.0) - 0.5) * 0.7
	return Vector3((zelle.x + 0.5 + versatz.x) * FELD, 0.0, (zelle.y + 0.5 + versatz.y) * FELD)


## Hackklotz mit Scheit (Holz) oder Stein (Steinbruch) zwischen dem Arbeitenden und dem Arbeitsort.
func _werkstueck(id: int, taetigkeit: String, ziel, ort: Vector3) -> void:
	var o := _ort_von(ziel)
	var art := ""
	if taetigkeit == "holzen" and o.get("art", "") == "holzplatz":
		art = "holz"
	elif taetigkeit == "steine" and o.get("art", "") == "steinbruch":
		art = "stein"
	var alt: Node3D = _werkstuecke.get(id)
	if art == "":
		if alt:
			alt.visible = false
		return
	if alt == null or alt.get_meta("art", "") != art:
		if alt:
			alt.queue_free()
		alt = _werkstueck_bauen(art)
		add_child(alt)
		_werkstuecke[id] = alt
	var zum_ort: Vector3 = o["pos"] - ort
	zum_ort.y = 0.0
	var richtung := zum_ort.normalized() if zum_ort.length() > 0.1 else Vector3.FORWARD
	alt.position = ort + richtung * 0.75
	alt.rotation.y = float(id) * 1.3
	alt.visible = true


func _werkstueck_bauen(art: String) -> Node3D:
	var k := Node3D.new()
	k.set_meta("art", art)
	if art == "holz":
		var klotz := Modelle.knoten(Modelle.KENNEY + "stump_roundDetailed.glb", Modelle.K * 0.55)
		k.add_child(klotz)
		var scheit := Modelle.knoten(Modelle.KENNEY + "log.glb", Modelle.K * 0.35)
		scheit.position = Vector3(0.35, 0, 0.45)
		scheit.rotation.y = 0.8
		k.add_child(scheit)
	else:
		var stein := Modelle.knoten(Modelle.KENNEY + "stone_largeB.glb", Modelle.K * 0.32)
		k.add_child(stein)
		var bruch := Modelle.knoten(Modelle.KENNEY + "stone_smallC.glb", Modelle.K * 0.6)
		bruch.position = Vector3(0.4, 0, 0.3)
		k.add_child(bruch)
	return k


## Niemand steht im Feuer oder im Brunnen: wer zu nah an deren Mitte ist, wird an den Rand geschoben.
const HINDERNISSE := {"brunnen": 1.6, "schlafplatz": 1.4}

func _ausweichen(p: Vector3, w: float) -> Vector3:
	if gelaende == null:
		return p
	for id in gelaende.orte:
		var o: Dictionary = gelaende.orte[id]
		var r: float = HINDERNISSE.get(String(o.get("art", "")), 0.0)
		if r <= 0.0:
			continue
		var d: Vector3 = p - o["pos"]
		d.y = 0.0
		if d.length() < r:
			var richtung := d.normalized() if d.length() > 0.05 else Vector3(cos(w), 0, sin(w))
			return o["pos"] + richtung * r
	return p


func _haltung(f: Node3D, id: int, taetigkeit: String, ziel, ort: Vector3) -> void:
	var o := _ort_von(ziel)
	match taetigkeit:
		"holzen", "steine", "bauen", "werkzeug", "ernten", "sammeln", "einbrechen", "trinken", "essen":
			f.art = taetigkeit
		"säen":
			f.art = "saeen"
		"schlafen", "ruhen":
			f.art = "schlafen"
		"reden", "tauschen":
			f.art = "reden"
		"versammlung":
			f.art = "reden" if versammlung_redner.has(id) else "stehen"
		"spielen":
			f.art = "spielen"
		_:
			f.art = "stehen"
	# Blick: Schlafende mit den Füßen zum Feuer, Arbeitende zum Ort, auf dem Feld die Reihe entlang
	if o.get("art", "") == "feld" and taetigkeit != "unterwegs":
		f.blick = PI / 2 if id % 2 == 0 else -PI / 2
	elif not o.is_empty() and taetigkeit != "unterwegs":
		var zum_ort: Vector3 = o["pos"] - ort
		if zum_ort.length() > 0.3:
			f.blick = atan2(zum_ort.x, zum_ort.z)
	else:
		f.blick = NAN


func _verstorben(id: int, b: Dictionary) -> void:
	if figuren.has(id):
		figuren[id].queue_free()
		figuren.erase(id)
		_marken.erase(id)
	if _graeber.has(id):
		return
	var grab := Node3D.new()
	grab.position = Vector3(float(b["x"]) * FELD, 0, float(b["y"]) * FELD)
	add_child(grab)
	var erde := MeshInstance3D.new()
	var huegel := SphereMesh.new()
	huegel.radius = 0.6
	huegel.height = 0.5
	erde.mesh = huegel
	erde.scale = Vector3(0.9, 1.0, 1.6)
	erde.material_override = Modelle.farbe(Color(0.4, 0.3, 0.2))
	grab.add_child(erde)
	var holz := Modelle.farbe(Color(0.45, 0.32, 0.2), 0.95, "holz", 1.0)
	for teil in [[Vector3(0.1, 1.0, 0.1), Vector3(0, 0.55, -0.9)], [Vector3(0.55, 0.1, 0.1), Vector3(0, 0.75, -0.9)]]:
		var balken := MeshInstance3D.new()
		var box := BoxMesh.new()
		box.size = teil[0]
		balken.mesh = box
		balken.position = teil[1]
		balken.material_override = holz
		grab.add_child(balken)
	_graeber[id] = grab


## Bewohner, dessen Figur am nächsten am Bildschirmpunkt liegt (für Auswahl per Klick).
func am_bildschirm(kamera: Camera3D, punkt: Vector2, radius := 40.0) -> int:
	var bester := -1
	var abstand := radius
	for id in figuren:
		var f: Node3D = figuren[id]
		if not f.visible:
			continue
		var p := f.global_position + Vector3(0, 1.0 * f.scale.y, 0)
		if kamera.is_position_behind(p):
			continue
		var d := kamera.unproject_position(p).distance_to(punkt)
		if d < abstand:
			abstand = d
			bester = id
	return bester
