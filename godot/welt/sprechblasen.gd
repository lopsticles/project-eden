extends CanvasLayer
## Sprechblasen und kleine Zeichen über den Köpfen (wie im Zielbild).
##
## Sprechblasen (docs/schnittstelle.md):
## - `bewohner[].rede` im Takt: der Satz erscheint, während das Gespräch läuft.
## - Ereignis `gespraech`: der ganze Wortwechsel – nur noch, wenn er nicht schon live zu sehen war
##   (ältere Server ohne `rede`). Unfreundlicher Eindruck → roter Rand und „!“.
## - Wer `reden` hat, aber (noch) nichts sagt, bekommt „…“.
## - Ereignis `tausch` mit Antwort, Ereignis `versammlung` (Einberufung, Reden, Ergebnis).
## - Reden auf laufenden Versammlungen aus `GET /api/regeln` (welt.gd fragt nach, solange jemand
##   auf einer Versammlung ist).
## Zeichen: `geben`, `nehmen`, `heimlich`, `ablegen`, `tausch` → „+3 Holz“ steigt über dem Kopf auf.
## Phase 8: `partnerschaft` (♥ bzw. abgewiesen/getrennt), `schwanger`, `geburt`.

const KOPF := 2.25  # Meter über dem Boden
const MAX_ABSTAND := 110.0  # weiter weg keine Blasen
const PAPIER := Color(0.98, 0.94, 0.84, 0.96)
const TINTE := Color(0.22, 0.15, 0.09)
const RAND := {"freundlich": Color(0.45, 0.62, 0.3), "neutral": Color(0.55, 0.42, 0.26),
	"unfreundlich": Color(0.8, 0.22, 0.18), "versammlung": Color(0.3, 0.42, 0.7)}
const WARE := {"nahrung": "Nahrung", "holz": "Holz", "stein": "Stein"}
const ZEICHEN_DAUER := 3.2
const MAX_AUSWEICHEN := 140.0  # weiter nach oben verschoben → Blase lieber weglassen
const LIVE_GILT := 90.0  # so lange (echte Sekunden) gilt ein Gespräch als live gesehen

signal angeklickt(id: int)  # Klick auf eine Blase → Bewohner auswählen (Profil zeigt das Gesagte)

var bewohner: Node3D  # welt/bewohner.gd
var gesagt := {}  # id → laufende Rede bzw. letzter Wortwechsel (fürs Profil)
var _gespraech_mit := {}  # id → mit wem das Gespräch in `gesagt` geführt wird
var kamera: Camera3D

var _blasen := {}  # id → {"knoten": Control, "label": Label, "text": String}
var _warteschlange := {}  # id → Array[{"text", "von", "bis", "eindruck"}]
var _rede := {}  # id → zuletzt gesehener Text aus `rede`
var _live := {}  # id → Zeitpunkt, an dem zuletzt `rede` kam
var _versammlung_reden := {}  # Versammlungs-ID → Anzahl schon gezeigter Reden
var _zeichen: Array = []  # [{"id", "text", "farbe", "von", "label"}]
var _zitat := RegEx.new()


func _ready() -> void:
	layer = 0  # unter den Leisten
	_zitat.compile("„([^“]*)“")


func _jetzt() -> float:
	return Time.get_ticks_msec() / 1000.0


static func _dauer(text: String) -> float:
	return clampf(2.5 + text.length() / 22.0, 3.0, 9.0)


## Satz an `id` hängen – nach dem, was dort schon wartet (ab `ab`, frühestens jetzt).
func _einreihen(id: int, text: String, eindruck := "neutral", ab := -1.0) -> float:
	if text.strip_edges().is_empty():
		return ab
	if not _warteschlange.has(id):
		_warteschlange[id] = []
	var liste: Array = _warteschlange[id]
	# Bei hohem Tempo nicht hinterherhinken: höchstens ein Satz wartet, ältere Wartende fallen weg
	while liste.size() >= 2 and liste[-1]["von"] > _jetzt():
		liste.pop_back()
	var von := maxf(_jetzt(), ab)
	if not liste.is_empty():
		von = maxf(von, liste[-1]["bis"])
	var bis := von + _dauer(text)
	liste.append({"text": text, "von": von, "bis": bis, "eindruck": eindruck})
	return bis


## bewohner[] aus dem Takt: neue Sätze aus `rede` sofort zeigen.
func takt(liste: Array) -> void:
	for b in liste:
		var id := int(b["id"])
		var rede = b.get("rede")
		if typeof(rede) != TYPE_DICTIONARY:
			_rede.erase(id)
			continue
		var text := String(rede.get("text", ""))
		_live[id] = _jetzt()
		if rede.has("mit") and rede["mit"] != null:
			_live[int(rede["mit"])] = _jetzt()
		if text != _rede.get(id, ""):
			_rede[id] = text
			_einreihen(id, text)
			_mitschreiben(id, String(b.get("name", "")), text, int(rede["mit"]) if rede.get("mit") != null else -1)


## Laufendes Gespräch fürs Profil mitschreiben (beide Seiten sehen denselben Wortwechsel).
func _mitschreiben(id: int, name: String, text: String, mit: int) -> void:
	var zeile := "%s: „%s“" % [name, text] if name != "" else "„%s“" % text
	for wer in [id, mit]:
		if wer < 0:
			continue
		var partner := mit if wer == id else id
		var bisher := String(gesagt.get(wer, ""))
		if int(_gespraech_mit.get(wer, -2)) == partner and bisher.length() < 600:
			if bisher.find(zeile) < 0:
				gesagt[wer] = bisher + " – " + zeile
		else:
			gesagt[wer] = zeile
			_gespraech_mit[wer] = partner


func _war_live(ids: Array) -> bool:
	for i in ids:
		if _jetzt() - float(_live.get(int(i), -1e9)) > LIVE_GILT:
			return false
	return true


## Ereignisse aus dem Takt.
func ereignisse(liste: Array) -> void:
	for e in liste:
		var art := String(e.get("art", ""))
		var beteiligte: Array = e.get("beteiligte", [])
		var daten: Dictionary = e.get("daten", {}) if typeof(e.get("daten")) == TYPE_DICTIONARY else {}
		var text := String(e.get("text", ""))
		match art:
			"gespraech":
				# Der ganze Wortwechsel („A und B reden. A: „…“ – B: „…““) ersetzt das Mitgeschriebene
				for wer in beteiligte.slice(0, 2):
					gesagt[int(wer)] = text
					_gespraech_mit[int(wer)] = -2
				_gespraech(beteiligte, daten, text)
			"geben", "nehmen", "heimlich", "ablegen":
				_ware(art, beteiligte, daten)
			"tausch":
				_tausch(beteiligte, daten, text)
			"versammlung":
				_versammlung(beteiligte, daten, text)
			"partnerschaft", "schwanger", "geburt":
				_familie(art, beteiligte, daten)


func _saetze(text: String) -> Array[String]:
	var saetze: Array[String] = []
	for treffer in _zitat.search_all(text):
		saetze.append(treffer.get_string(1))
	return saetze


func _gespraech(beteiligte: Array, daten: Dictionary, text: String) -> void:
	if beteiligte.size() < 2 or _war_live(beteiligte.slice(0, 2)):
		return
	var saetze := _saetze(text)
	if saetze.size() < 2:
		return
	var a := int(beteiligte[0])
	var b := int(beteiligte[1])
	var ende_a := _einreihen(a, saetze[0], String(daten.get("eindruck_a", "neutral")))
	_einreihen(b, saetze[1], String(daten.get("eindruck_b", "neutral")), ende_a - _dauer(saetze[0]) * 0.15)


func _menge(daten: Dictionary, ware_feld := "ware", menge_feld := "menge") -> String:
	var menge := float(daten.get(menge_feld, 0.0))
	var zahl := str(int(menge)) if is_equal_approx(menge, roundf(menge)) else "%.1f" % menge
	var ware := String(daten.get(ware_feld, ""))
	return "%s %s" % [zahl, WARE.get(ware, ware)]


func _ware(art: String, beteiligte: Array, daten: Dictionary) -> void:
	if beteiligte.is_empty():
		return
	var was := _menge(daten)
	var handelnder := int(beteiligte[0])
	var anderer := int(beteiligte[1]) if beteiligte.size() > 1 else -1
	match art:
		"geben":
			_zeichen_neu(handelnder, "−" + was, Color(0.95, 0.85, 0.6))
			if anderer >= 0:
				_zeichen_neu(anderer, "+" + was + " geschenkt", Color(0.6, 0.95, 0.55))
		"nehmen":
			_zeichen_neu(handelnder, "+" + was, Color(0.95, 0.85, 0.6))
			if anderer >= 0:
				_zeichen_neu(anderer, "−" + was, Color(0.95, 0.75, 0.55))
		"heimlich":
			# Das sehen nur wir (und wer es beobachtet hat) – darum gedämpft, in Violett
			_zeichen_neu(handelnder, "heimlich +" + was, Color(0.78, 0.6, 0.95))
		"ablegen":
			_zeichen_neu(handelnder, was + " ins Lager", Color(0.85, 0.85, 0.8))


func _familie(art: String, beteiligte: Array, daten: Dictionary) -> void:
	var rosa := Color(1.0, 0.6, 0.72)
	match art:
		"partnerschaft":
			if beteiligte.size() < 2:
				return
			var a := int(beteiligte[0])
			var b := int(beteiligte[1])
			match String(daten.get("stand", "")):
				"angenommen":
					_zeichen_neu(a, "♥", rosa)
					_zeichen_neu(b, "♥", rosa)
				"abgelehnt":
					_zeichen_neu(b, "abgewiesen", Color(0.85, 0.75, 0.7))
				"beendet":
					_zeichen_neu(a, "getrennt", Color(0.75, 0.7, 0.8))
					_zeichen_neu(b, "getrennt", Color(0.75, 0.7, 0.8))
		"schwanger":
			if not beteiligte.is_empty():
				_zeichen_neu(int(beteiligte[0]), "erwartet ein Kind", rosa)
		"geburt":
			# [Kind, Mutter, Vater] – das Kind ist erst ab dem nächsten Takt zu sehen
			for i in range(1, beteiligte.size()):
				if beteiligte[i] != null:
					_zeichen_neu(int(beteiligte[i]), "+1 Kind", rosa)


func _tausch(beteiligte: Array, daten: Dictionary, text: String) -> void:
	if beteiligte.size() < 2:
		return
	var a := int(beteiligte[0])
	var b := int(beteiligte[1])
	var angenommen: bool = daten.get("angenommen", false)
	var gibt := _menge(daten)
	var will := _menge(daten, "will_ware", "will_menge")
	if angenommen:
		_zeichen_neu(a, "⇄ %s gegen %s" % [gibt, will], Color(0.6, 0.9, 0.95))
		_zeichen_neu(b, "⇄ %s gegen %s" % [will, gibt], Color(0.6, 0.9, 0.95))
	else:
		_zeichen_neu(a, "Tausch abgelehnt", Color(0.95, 0.6, 0.5))
	var saetze := _saetze(text)
	if not saetze.is_empty():
		_einreihen(b, saetze[-1], "neutral" if angenommen else "unfreundlich")


func _versammlung(beteiligte: Array, daten: Dictionary, text: String) -> void:
	var stand := String(daten.get("stand", ""))
	var vid := int(daten.get("id", -1))
	match stand:
		"einberufen":
			if beteiligte.is_empty():
				return
			var anliegen := text.get_slice("): ", 1) if text.contains("): ") else ""
			var stunde := int(daten.get("stunde", -1))
			var ruf := "Versammlung um %d Uhr!" % stunde if stunde >= 0 else "Versammlung!"
			_einreihen(int(beteiligte[0]), ruf + ("\n" + anliegen if anliegen != "" else ""), "versammlung")
		"beendet":
			# Reden, die nicht schon live kamen, nachträglich zeigen; dann das Ergebnis über allen
			var reden: Array = daten.get("reden", [])
			var ab := _jetzt()
			for i in range(int(_versammlung_reden.get(vid, 0)), reden.size()):
				var r = reden[i]
				if typeof(r) == TYPE_ARRAY and r.size() >= 2:
					ab = _einreihen(int(r[0]), String(r[1]), "versammlung", ab) - 0.4
			_versammlung_reden[vid] = reden.size()
			var angenommen: bool = daten.get("angenommen", false)
			var ergebnis := "angenommen" if angenommen else ("abgelehnt" if text.contains("Abstimmung") else "")
			if ergebnis != "":
				for i in beteiligte:
					_zeichen_neu(int(i), ergebnis,
						Color(0.6, 0.95, 0.55) if angenommen else Color(0.95, 0.6, 0.5))


## Laufende Versammlungen aus GET /api/regeln: neue Reden gleich zeigen.
## Jede Rede trägt die Bewohner-`id`; `namen` (Name → ID) nur für ältere Server ohne `id`.
func versammlungen(liste: Array, namen: Dictionary) -> void:
	for v in liste:
		if String(v.get("stand", "")) != "laeuft":
			continue
		var vid := int(v.get("id", -1))
		var reden: Array = v.get("reden", [])
		var gezeigt := int(_versammlung_reden.get(vid, 0))
		for i in range(gezeigt, reden.size()):
			var r: Dictionary = reden[i]
			var id := int(r["id"]) if r.get("id") != null else int(namen.get(String(r.get("name", "")), -1))
			if id >= 0:
				_einreihen(id, String(r.get("text", "")), "versammlung")
		_versammlung_reden[vid] = maxi(gezeigt, reden.size())


func _zeichen_neu(id: int, text: String, farbe: Color) -> void:
	var label := Label.new()
	label.text = text
	label.add_theme_font_size_override("font_size", 17)
	label.add_theme_color_override("font_color", farbe)
	label.add_theme_color_override("font_outline_color", Color(0.1, 0.07, 0.04, 0.9))
	label.add_theme_constant_override("outline_size", 6)
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	label.visible = false
	add_child(label)
	# mehrere Zeichen am selben Kopf nacheinander, nicht übereinander
	var von := _jetzt()
	for z in _zeichen:
		if z["id"] == id:
			von = maxf(von, z["von"] + 0.9)
	_zeichen.append({"id": id, "text": text, "von": von, "label": label})


func _blase(id: int) -> Dictionary:
	if _blasen.has(id):
		return _blasen[id]
	var tafel := PanelContainer.new()
	tafel.mouse_filter = Control.MOUSE_FILTER_STOP
	tafel.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	tafel.tooltip_text = "Anklicken: ganzes Gespräch im Profil"
	tafel.gui_input.connect(func(e: InputEvent) -> void:
		if e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT:
			angeklickt.emit(id)
			tafel.accept_event())
	var label := Label.new()
	label.add_theme_color_override("font_color", TINTE)
	label.add_theme_font_size_override("font_size", 15)
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	tafel.add_child(label)
	var spitze := Polygon2D.new()
	spitze.polygon = PackedVector2Array([Vector2(-7, 0), Vector2(7, 0), Vector2(0, 10)])
	spitze.color = PAPIER
	tafel.add_child(spitze)
	tafel.visible = false  # erst zeigen, wenn der Umbruch steht (_process)
	add_child(tafel)
	_blasen[id] = {"knoten": tafel, "label": label, "spitze": spitze, "text": "", "eindruck": "", "hoehe": 0.0}
	return _blasen[id]


func _stil(eindruck: String) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = PAPIER
	s.border_color = RAND.get(eindruck, RAND["neutral"])
	s.set_border_width_all(3 if eindruck in ["unfreundlich", "versammlung"] else 2)
	s.set_corner_radius_all(12)
	s.content_margin_left = 10
	s.content_margin_right = 10
	s.content_margin_top = 5
	s.content_margin_bottom = 5
	s.shadow_color = Color(0, 0, 0, 0.25)
	s.shadow_size = 3
	return s


## Kopfpunkt auf dem Bildschirm, oder null, wenn hinter der Kamera / zu weit weg / unbekannt.
func _kopf(id: int):
	if not bewohner.figuren.has(id):
		return null
	var f: Node3D = bewohner.figuren[id]
	var p := f.global_position + Vector3(0, KOPF * f.scale.y, 0)  # Kinder sind kleiner
	if kamera.is_position_behind(p) or kamera.global_position.distance_to(p) > MAX_ABSTAND:
		return null
	return kamera.unproject_position(p)


func _process(_delta: float) -> void:
	if bewohner == null or kamera == null:
		return
	var jetzt := _jetzt()
	var sichtbar := {}
	var redner := {}
	# Nahe Figuren zuerst: ihre Blasen stehen am Kopf, fernere weichen aus
	var reihenfolge: Array = bewohner.figuren.keys()
	reihenfolge.sort_custom(func(a, b): return _abstand(a) < _abstand(b))
	var belegt: Array[Rect2] = []
	for id in reihenfolge:
		var inhalt := _aktuell(id, jetzt)
		if inhalt.is_empty():
			continue
		if inhalt["eindruck"] == "versammlung":
			redner[id] = true
		var punkt = _kopf(id)
		if punkt == null:
			continue
		var b := _blase(id)
		if b["text"] != inhalt["text"] or b["eindruck"] != inhalt["eindruck"]:
			b["text"] = inhalt["text"]
			b["eindruck"] = inhalt["eindruck"]
			var label: Label = b["label"]
			label.text = ("! " if inhalt["eindruck"] == "unfreundlich" else "") + inhalt["text"]
			# kurze Blase („…“) ohne Umbruch, Sätze mit fester Breite und Umbruch
			var kurz: bool = inhalt["text"].length() <= 3
			label.autowrap_mode = TextServer.AUTOWRAP_OFF if kurz else TextServer.AUTOWRAP_WORD_SMART
			label.custom_minimum_size = Vector2(0 if kurz else 230, 0)
			# Breite gleich setzen: Sonst misst der Umbruch im ersten Bild mit der alten Breite
			# (bei einer neuen Blase 0) und die Blase wird für ein Bild bildschirmhoch.
			label.size = Vector2(label.custom_minimum_size.x, 0)
			b["knoten"].add_theme_stylebox_override("panel", _stil(inhalt["eindruck"]))
			b["hoehe"] = _texthoehe(label, label.text, 0 if kurz else 230)
		var tafel: PanelContainer = b["knoten"]
		tafel.reset_size()  # Größe folgt dem Text (Umbruch steht erst nach dem Layout fest)
		# Eine neue Blase misst ihren Umbruch in den ersten Bildern noch mit falscher Breite und
		# wird dann Hunderte Pixel hoch und fast leer: so lange unsichtbar lassen (und nicht
		# mitzählen), bis die Höhe zum Text passt.
		var label_jetzt: Label = b["label"]
		if label_jetzt.size.y > float(b["hoehe"]) * 1.5 + 12.0:
			tafel.visible = false
			sichtbar[id] = true  # behalten, im nächsten Bild steht der Umbruch
			continue
		var rect := Rect2(punkt - Vector2(tafel.size.x / 2.0, tafel.size.y + 10.0), tafel.size)
		var versetzt := _ausweichen(rect, belegt)
		if versetzt.position.y < rect.position.y - MAX_AUSWEICHEN:
			tafel.visible = false  # kein Platz: lieber gar keine Blase als ein Knäuel
			continue
		belegt.append(versetzt.grow(3.0))
		tafel.position = versetzt.position
		var spitze: Polygon2D = b["spitze"]
		spitze.position = Vector2(tafel.size.x / 2.0, tafel.size.y - 1.0)
		spitze.visible = versetzt.position == rect.position
		tafel.visible = true
		sichtbar[id] = true
	bewohner.versammlung_redner = redner
	for id in _blasen.keys():
		if not sichtbar.has(id):
			_blasen[id]["knoten"].queue_free()
			_blasen.erase(id)
	_zeichen_zeigen(jetzt, sichtbar)


## Höhe, die `text` in der Schrift von `label` bei `breite` Pixeln Umbruch braucht (0 = ohne Umbruch).
static func _texthoehe(label: Label, text: String, breite: int) -> float:
	var schrift := label.get_theme_font("font")
	var groesse := label.get_theme_font_size("font_size")
	if breite <= 0:
		return schrift.get_height(groesse)
	return schrift.get_multiline_string_size(text, HORIZONTAL_ALIGNMENT_CENTER, breite, groesse).y


func _abstand(id: int) -> float:
	return kamera.global_position.distance_to(bewohner.figuren[id].global_position)


## Rechteck so weit nach oben schieben, bis es keine belegte Fläche mehr schneidet.
static func _ausweichen(rect: Rect2, belegt: Array[Rect2]) -> Rect2:
	var r := rect
	for _versuch in 12:
		var frei := true
		for x in belegt:
			if x.intersects(r):
				r.position.y = x.position.y - r.size.y - 1.0
				frei = false
		if frei:
			return r
	return Rect2(r.position - Vector2(0, 1e6), r.size)


func _zeichen_zeigen(jetzt: float, blasen: Dictionary) -> void:
	var rest: Array = []
	for z in _zeichen:
		var label: Label = z["label"]
		var t: float = (jetzt - z["von"]) / ZEICHEN_DAUER
		if t >= 1.0:
			label.queue_free()
			continue
		rest.append(z)
		var punkt = _kopf(z["id"])
		if t < 0.0 or punkt == null:
			label.visible = false
			continue
		label.reset_size()
		# über dem Kopf – oder über der Sprechblase, wenn er gerade etwas sagt; steigt auf und verblasst
		var unten: float = punkt.y - 34.0
		if blasen.has(z["id"]):
			unten = _blasen[z["id"]]["knoten"].position.y - label.size.y + 4.0
		label.position = Vector2(punkt.x - label.size.x / 2.0, unten - 46.0 * t)
		label.modulate.a = 1.0 - smoothstep(0.6, 1.0, t)
		label.visible = true
	_zeichen = rest


## Was über `id` steht: laufender Satz, sonst „…“ beim Reden.
func _aktuell(id: int, jetzt: float) -> Dictionary:
	var liste: Array = _warteschlange.get(id, [])
	while not liste.is_empty() and liste[0]["bis"] < jetzt:
		liste.pop_front()
	if not liste.is_empty() and liste[0]["von"] <= jetzt:
		return liste[0]
	# Bei langsamem Tempo dauert ein Gespräch viel länger als die Anzeigezeit eines Satzes:
	# Der zuletzt gesagte Satz bleibt stehen, solange die Rede läuft.
	if _rede.has(id) and String(_rede[id]) != "":
		return {"text": _rede[id], "eindruck": "neutral"}
	var d: Dictionary = bewohner.daten.get(id, {})
	if String(d.get("taetigkeit", "")) in ["reden", "tauschen"]:
		return {"text": "…", "eindruck": "neutral"}
	return {}
