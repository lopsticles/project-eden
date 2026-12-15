extends CanvasLayer
## Steuern wie in der 2D-Ansicht: Pause/Weiter, Tempo, Zugangsschlüssel (oben) und die
## Eingriffe des God Mode (unten rechts) mit ihren Dialogen. Spricht dieselbe Schnittstelle an
## (POST /api/steuerung, /api/eingriff, GET /api/rechte, Kopfzeile X-Eden-Schluessel).
## Der Schlüssel wird in user://bedienung.cfg gemerkt (im Browser im Speicher der Seite).

signal status_neu(status: Dictionary)

const GOLD := Color(0.86, 0.7, 0.42)
const HELL := Color(0.98, 0.93, 0.82)
const LEISE := Color(0.82, 0.76, 0.64)
const WARNUNG := Color(1.0, 0.62, 0.38)
const ABLAGE := "user://bedienung.cfg"

## Die Eingriffe wie in der 2D-Ansicht (app.js, EINGRIFFE): Regler [name, Beschriftung, min, max,
## Schritt, Wert, Format] und Mengenfelder [name, Beschriftung].
const EINGRIFFE := {
	"duerre": {
		"knopf": "Trockenheit",
		"text": "Die Felder wachsen kaum noch, im Wald gibt es weniger zu sammeln, und die Hitze macht durstig. Die Dürre endet von selbst.",
		"regler": [["tage", "Dauer", 5, 180, 5, 60, "tage"], ["staerke", "Stärke", 0.1, 1.0, 0.05, 0.7, "prozent"]],
	},
	"regen": {"knopf": "Regen", "text": "Beendet die Dürre sofort."},
	"seuche": {
		"knopf": "Krankheit",
		"text": "Ein Teil des Dorfes erkrankt auf einen Schlag schwer. Gut Versorgte erholen sich, Hungernde nicht.",
		"regler": [["anteil", "Anteil der Erkrankten", 0.05, 1.0, 0.05, 0.5, "prozent"]],
	},
	"vorrat": {
		"knopf": "Neue Ressourcen",
		"text": "Eine Lieferung ins Lager – oder mit Minus ein Verlust (Diebstahl, Feuer, Fäulnis).",
		"mengen": [["nahrung", "Nahrung (Portionen)"], ["holz", "Holz"], ["stein", "Stein"]],
	},
}

var basis := ""  # http(s)://host:port – setzt welt.gd
var _status := {}
var _schluessel := ""
var _darf_steuern := false
var _schluessel_noetig := false
var _gemeldeter_grund := ""  # zuletzt gemeldeter pause_grund, damit die Meldung nur einmal kommt

var _lauf: Button
var _tempo: Label
var _schloss: Button
var _meldung: Label
var _meldung_bis := 0.0
var _abdunkeln: ColorRect
var _dialog: PanelContainer
var _dialog_titel: Label
var _dialog_text: Label
var _dialog_felder: VBoxContainer
var _dialog_fehler: Label
var _dialog_ok: Button
var _offener_eingriff := ""
var _werte := {}  # Feldname → HSlider / SpinBox des offenen Dialogs
var _schluessel_dialog: PanelContainer
var _schluessel_eingabe: LineEdit
var _schluessel_fehler: Label
var _schluessel_antwort := ""
signal _schluessel_fertig


func _ready() -> void:
	layer = 2
	var ablage := ConfigFile.new()
	if ablage.load(ABLAGE) == OK:
		_schluessel = String(ablage.get_value("zugang", "schluessel", ""))
	var wurzel := Control.new()
	wurzel.set_anchors_preset(Control.PRESET_FULL_RECT)
	wurzel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(wurzel)
	_leiste_bauen(wurzel)
	_eingriffe_bauen(wurzel)
	_meldung = _label("", 16, HELL)
	_meldung.anchor_left = 1.0
	_meldung.anchor_right = 1.0
	_meldung.anchor_top = 1.0
	_meldung.anchor_bottom = 1.0
	_meldung.offset_left = -640
	_meldung.offset_right = -14
	_meldung.offset_top = -110
	_meldung.offset_bottom = -76
	_meldung.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_meldung.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.8))
	_meldung.add_theme_constant_override("outline_size", 6)
	wurzel.add_child(_meldung)
	_abdunkeln = ColorRect.new()
	_abdunkeln.color = Color(0, 0, 0, 0.45)
	_abdunkeln.set_anchors_preset(Control.PRESET_FULL_RECT)
	_abdunkeln.visible = false
	wurzel.add_child(_abdunkeln)
	_dialog_bauen(wurzel)
	_schluessel_dialog_bauen(wurzel)


## Die Steuerleiste unten links (darüber steht die Verbindungszeile der Oberfläche).
func _leiste_bauen(wurzel: Control) -> void:
	var t := _tafel(wurzel)
	t.anchor_top = 1.0
	t.anchor_bottom = 1.0
	t.grow_vertical = Control.GROW_DIRECTION_BEGIN
	t.offset_left = 14
	t.offset_bottom = -12
	var reihe := HBoxContainer.new()
	reihe.add_theme_constant_override("separation", 6)
	t.add_child(reihe)
	_lauf = _knopf(reihe, "Pause", "Pause / Weiter (Leertaste)", _lauf_umschalten)
	_lauf.custom_minimum_size.x = 92
	_knopf(reihe, "−", "Langsamer", _tempo_stufe.bind(-1)).custom_minimum_size.x = 36
	_tempo = _label("–", 17, HELL)
	_tempo.autowrap_mode = TextServer.AUTOWRAP_OFF
	_tempo.custom_minimum_size.x = 118
	_tempo.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_tempo.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	_tempo.tooltip_text = "Simulationstempo"
	_tempo.mouse_filter = Control.MOUSE_FILTER_PASS
	reihe.add_child(_tempo)
	_knopf(reihe, "+", "Schneller", _tempo_stufe.bind(1)).custom_minimum_size.x = 36
	_schloss = _knopf(reihe, "Schlüssel", "Zugangsschlüssel zum Steuern", _schloss_gedrueckt)
	_schloss.visible = false
	if not OS.has_feature("web"):
		_knopf(reihe, "2D", "2D-Ansicht im Browser öffnen", _zu_2d)


func start() -> void:
	_rechte_laden()


func status_setzen(status: Dictionary) -> void:
	_status = status
	if _lauf == null:
		return
	var pausiert: bool = status.get("pausiert", false)
	# von selbst angehalten (Budget, Schlüssel-/Guthabenlimit beim Anbieter): anders als eine
	# gewöhnliche Pause zeigen, wie die 2D-Ansicht („angehalten: Limit erreicht“)
	var grund := String(status.get("pause_grund", "")) if pausiert and status.get("pause_grund") != null else ""
	_lauf.text = "Weiter" if pausiert else "Pause"
	if grund != "":
		_tempo.text = "Limit erreicht"
		_tempo.add_theme_color_override("font_color", WARNUNG)
		_tempo.tooltip_text = "Von selbst angehalten: %s
Limit beheben, dann mit „Weiter“ fortsetzen." % grund
		if grund != _gemeldeter_grund:
			melden("Welt angehalten – Limit erreicht: " + grund, 12.0)
	else:
		_tempo.text = "Pause" if pausiert else tempo_text(float(status.get("tempo", 0.0)))
		_tempo.add_theme_color_override("font_color", HELL)
		_tempo.tooltip_text = "Simulationstempo"
	_gemeldeter_grund = grund


## Tempo (simulierte Stunden je Sekunde) lesbar: langsam als „1 Tag/Std“, schnell als „×10“.
static func tempo_text(tempo: float) -> String:
	if tempo <= 0.0:
		return "maximal"
	if tempo < 1.0:
		var tage := snappedf(tempo * 3600.0 / 24.0, 0.1)
		return "%s %s/Std" % [_zahl(tage), "Tag" if is_equal_approx(tage, 1.0) else "Tage"]
	return "×%s" % _zahl(snappedf(tempo, 0.1))


static func _zahl(x: float) -> String:
	return str(int(x)) if is_equal_approx(x, roundf(x)) else ("%.1f" % x).replace(".", ",")


func _process(_delta: float) -> void:
	if _meldung.text != "" and Time.get_ticks_msec() / 1000.0 > _meldung_bis:
		_meldung.text = ""


func _unhandled_key_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_SPACE:
		if not _abdunkeln.visible:
			_lauf_umschalten()
			get_viewport().set_input_as_handled()


func melden(text: String, sekunden := 6.0) -> void:
	_meldung.text = text
	_meldung_bis = Time.get_ticks_msec() / 1000.0 + sekunden


# --- Steuern ---------------------------------------------------------------------------------

func _lauf_umschalten() -> void:
	if _status.is_empty():
		return
	_steuern({"aktion": "weiter" if _status.get("pausiert", false) else "pause"})


func _tempo_stufe(richtung: int) -> void:
	var tempi: Array = _status.get("tempi", [])
	if tempi.is_empty():
		return
	var tempo := float(_status.get("tempo", 0.0))
	# „maximal“ (0) ist die schnellste Stufe; ein Zwischenwert (z. B. von der Kommandozeile)
	# geht zur nächsten Stufe in der gewünschten Richtung
	var rang := func(t: float) -> float: return INF if t <= 0.0 else t
	var jetzt: float = rang.call(tempo)
	var wahl = null
	for t in tempi:
		var r: float = rang.call(float(t))
		if (richtung > 0 and r > jetzt and (wahl == null or r < rang.call(float(wahl)))) 				or (richtung < 0 and r < jetzt and (wahl == null or r > rang.call(float(wahl)))):
			wahl = t
	if wahl != null:
		_steuern({"aktion": "tempo", "tempo": wahl})


func _steuern(daten: Dictionary) -> void:
	var a := await senden("/api/steuerung", daten)
	if a["code"] == 200 and a["daten"] is Dictionary:
		_status.merge(a["daten"], true)
		status_setzen(_status)
		status_neu.emit(_status)
	elif a["code"] != 401:
		melden(fehlertext(a, "Steuern nicht möglich."))


func _zu_2d() -> void:
	OS.shell_open(basis + "/2d")


# --- Zugangsschlüssel ------------------------------------------------------------------------

func _rechte_laden() -> void:
	var a := await anfrage("/api/rechte", HTTPClient.METHOD_GET)
	if a["code"] == 200 and a["daten"] is Dictionary:
		_darf_steuern = a["daten"].get("darf_steuern", false)
		_schluessel_noetig = a["daten"].get("schluessel_noetig", false)
	if _schloss:
		_schloss.visible = _schluessel_noetig
		_schloss.text = "Abmelden" if _darf_steuern and _schluessel_noetig else "Schlüssel"


func _schluessel_merken(wert: String) -> void:
	_schluessel = wert
	var ablage := ConfigFile.new()
	ablage.load(ABLAGE)
	ablage.set_value("zugang", "schluessel", wert)
	ablage.save(ABLAGE)


func _schloss_gedrueckt() -> void:
	if _darf_steuern and _schluessel_noetig and _schluessel != "":
		_schluessel_merken("")  # abmelden
	elif not _darf_steuern:
		var neu := await _frag_nach_schluessel(false)
		if neu != "":
			_schluessel_merken(neu)
	await _rechte_laden()
	if not _darf_steuern and _schluessel != "":
		_schluessel_merken("")
		melden("Dieser Schlüssel stimmt nicht.")


## Zeigt den Schlüssel-Dialog; "" = abgebrochen.
func _frag_nach_schluessel(falsch: bool) -> String:
	_schluessel_fehler.visible = falsch
	_schluessel_eingabe.text = ""
	_abdunkeln.visible = true
	_schluessel_dialog.visible = true
	_mittig.call_deferred(_schluessel_dialog)
	_schluessel_eingabe.grab_focus()
	await _schluessel_fertig
	_schluessel_dialog.visible = false
	_abdunkeln.visible = _dialog.visible
	return _schluessel_antwort


# --- HTTP ------------------------------------------------------------------------------------

## POST mit Schlüssel; fragt bei 401 danach (wie senden() in app.js).
func senden(pfad: String, daten: Dictionary) -> Dictionary:
	var a := {}
	for versuch in 3:
		a = await anfrage(pfad, HTTPClient.METHOD_POST, JSON.stringify(daten))
		if a["code"] != 401:
			return a
		var neu := await _frag_nach_schluessel(versuch > 0 or _schluessel != "")
		if neu == "":
			return a
		_schluessel_merken(neu)
		await _rechte_laden()
	return a


## → {"code": HTTP-Code (0 = keine Verbindung), "daten": JSON oder null}
func anfrage(pfad: String, methode: int, inhalt := "") -> Dictionary:
	var h := HTTPRequest.new()
	h.timeout = 10.0
	add_child(h)
	var kopf := PackedStringArray(["Content-Type: application/json", "X-Eden-Schluessel: " + _schluessel])
	var a := {"code": 0, "daten": null}
	if h.request(basis + pfad, kopf, methode, inhalt) == OK:
		var r: Array = await h.request_completed
		a["code"] = int(r[1])
		a["daten"] = JSON.parse_string((r[3] as PackedByteArray).get_string_from_utf8())
	h.queue_free()
	return a


static func fehlertext(a: Dictionary, sonst: String) -> String:
	if a["code"] == 0:
		return "Keine Verbindung zum Server."
	var d = a["daten"]
	if d is Dictionary and d.get("detail") is String:
		return String(d["detail"])
	return sonst


# --- God Mode --------------------------------------------------------------------------------

func _eingriffe_bauen(wurzel: Control) -> void:
	var t := _tafel(wurzel)
	t.anchor_left = 1.0
	t.anchor_right = 1.0
	t.anchor_top = 1.0
	t.anchor_bottom = 1.0
	t.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	t.grow_vertical = Control.GROW_DIRECTION_BEGIN
	t.offset_right = -14
	t.offset_bottom = -12
	var reihe := HBoxContainer.new()
	reihe.add_theme_constant_override("separation", 6)
	t.add_child(reihe)
	var titel := _label("God Mode", 17, GOLD)
	titel.autowrap_mode = TextServer.AUTOWRAP_OFF
	titel.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	reihe.add_child(titel)
	for art in EINGRIFFE:
		_knopf(reihe, String(EINGRIFFE[art]["knopf"]), String(EINGRIFFE[art]["text"]), _eingriff_oeffnen.bind(art))


func _dialog_bauen(wurzel: Control) -> void:
	_dialog = _tafel(wurzel)
	_dialog.set_anchors_preset(Control.PRESET_CENTER)
	_dialog.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_dialog.grow_vertical = Control.GROW_DIRECTION_BOTH
	_dialog.custom_minimum_size = Vector2(460, 0)
	_dialog.visible = false
	var s := VBoxContainer.new()
	s.add_theme_constant_override("separation", 10)
	_dialog.add_child(s)
	_dialog_titel = _label("", 22, GOLD)
	s.add_child(_dialog_titel)
	_dialog_text = _label("", 15, LEISE)
	_dialog_text.custom_minimum_size.x = 430
	s.add_child(_dialog_text)
	_dialog_felder = VBoxContainer.new()
	_dialog_felder.add_theme_constant_override("separation", 8)
	s.add_child(_dialog_felder)
	_dialog_fehler = _label("", 15, Color(1.0, 0.55, 0.45))
	_dialog_fehler.visible = false
	s.add_child(_dialog_fehler)
	var knoepfe := HBoxContainer.new()
	knoepfe.alignment = BoxContainer.ALIGNMENT_END
	knoepfe.add_theme_constant_override("separation", 8)
	s.add_child(knoepfe)
	_knopf(knoepfe, "Abbrechen", "", _eingriff_schliessen)
	_dialog_ok = _knopf(knoepfe, "Auslösen", "", _eingriff_ausloesen)
	_dialog_ok.add_theme_color_override("font_color", GOLD)


func _eingriff_oeffnen(art: String) -> void:
	_offener_eingriff = art
	var e: Dictionary = EINGRIFFE[art]
	_dialog_titel.text = String(e["knopf"])
	_dialog_text.text = String(e["text"])
	_dialog_fehler.visible = false
	_werte.clear()
	for k in _dialog_felder.get_children():
		k.queue_free()
	for r in e.get("regler", []):
		var zeile := HBoxContainer.new()
		var name := _label(String(r[1]), 16, HELL)
		name.custom_minimum_size.x = 190
		name.autowrap_mode = TextServer.AUTOWRAP_OFF
		zeile.add_child(name)
		var regler := HSlider.new()
		regler.min_value = r[2]
		regler.max_value = r[3]
		regler.step = r[4]
		regler.value = r[5]
		regler.custom_minimum_size.x = 170
		regler.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		zeile.add_child(regler)
		var anzeige := _label("", 16, HELL)
		anzeige.autowrap_mode = TextServer.AUTOWRAP_OFF
		anzeige.custom_minimum_size.x = 70
		anzeige.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		zeile.add_child(anzeige)
		var format := String(r[6])
		var zeigen := func(w: float) -> void:
			anzeige.text = ("%d Tage" % int(w)) if format == "tage" else ("%d %%" % roundi(w * 100.0))
		regler.value_changed.connect(zeigen)
		zeigen.call(regler.value)
		_dialog_felder.add_child(zeile)
		_werte[String(r[0])] = regler
	for m in e.get("mengen", []):
		var zeile := HBoxContainer.new()
		var name := _label(String(m[1]), 16, HELL)
		name.custom_minimum_size.x = 190
		name.autowrap_mode = TextServer.AUTOWRAP_OFF
		zeile.add_child(name)
		var feld := SpinBox.new()
		feld.min_value = -100000
		feld.max_value = 100000
		feld.step = 50
		feld.value = 0
		feld.custom_minimum_size.x = 160
		zeile.add_child(feld)
		_dialog_felder.add_child(zeile)
		_werte[String(m[0])] = feld
	_abdunkeln.visible = true
	_dialog.visible = true
	_mittig.call_deferred(_dialog)  # erst wenn die neuen Felder ihre Größe kennen


## Auf Mindestgröße bringen und mittig setzen. Zweimal: Umbrochener Text kennt seine Höhe erst,
## wenn seine Breite feststeht.
func _mittig(c: Control) -> void:
	for i in 2:
		c.reset_size()
		c.set_anchors_and_offsets_preset(Control.PRESET_CENTER, Control.PRESET_MODE_MINSIZE)
		await get_tree().process_frame


func _eingriff_schliessen() -> void:
	_dialog.visible = false
	_abdunkeln.visible = false
	_offener_eingriff = ""


func _eingriff_ausloesen() -> void:
	if _offener_eingriff == "":
		return
	var daten := {"art": _offener_eingriff}
	for name in _werte:
		var feld = _werte[name]
		if feld is SpinBox:
			(feld as SpinBox).apply()
		daten[name] = feld.value
	_dialog_ok.disabled = true
	var a := await senden("/api/eingriff", daten)
	_dialog_ok.disabled = false
	if a["code"] == 200:
		_eingriff_schliessen()
		var d = a["daten"]
		melden(String(d.get("text", "Eingriff ausgelöst.")) if d is Dictionary else "Eingriff ausgelöst.")
	elif a["code"] != 401 or _dialog.visible:
		_dialog_fehler.text = fehlertext(a, "Eingriff nicht möglich.")
		_dialog_fehler.visible = true


func _schluessel_dialog_bauen(wurzel: Control) -> void:
	_schluessel_dialog = _tafel(wurzel)
	_schluessel_dialog.set_anchors_preset(Control.PRESET_CENTER)
	_schluessel_dialog.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_schluessel_dialog.grow_vertical = Control.GROW_DIRECTION_BOTH
	_schluessel_dialog.custom_minimum_size = Vector2(440, 0)
	_schluessel_dialog.visible = false
	var s := VBoxContainer.new()
	s.add_theme_constant_override("separation", 10)
	_schluessel_dialog.add_child(s)
	s.add_child(_label("Zugangsschlüssel", 22, GOLD))
	var hinweis := _label("Zum Steuern und Eingreifen ist ein Schlüssel nötig. Er wird beim Start von „eden server“ angezeigt. Zuschauen geht auch ohne.", 15, LEISE)
	hinweis.custom_minimum_size.x = 410
	s.add_child(hinweis)
	_schluessel_eingabe = LineEdit.new()
	_schluessel_eingabe.secret = true
	_schluessel_eingabe.placeholder_text = "Schlüssel"
	_schluessel_eingabe.text_submitted.connect(func(_t): _schluessel_schliessen(true))
	s.add_child(_schluessel_eingabe)
	_schluessel_fehler = _label("Dieser Schlüssel stimmt nicht.", 15, Color(1.0, 0.55, 0.45))
	s.add_child(_schluessel_fehler)
	var knoepfe := HBoxContainer.new()
	knoepfe.alignment = BoxContainer.ALIGNMENT_END
	knoepfe.add_theme_constant_override("separation", 8)
	s.add_child(knoepfe)
	_knopf(knoepfe, "Abbrechen", "", _schluessel_schliessen.bind(false))
	_knopf(knoepfe, "Anmelden", "", _schluessel_schliessen.bind(true)).add_theme_color_override("font_color", GOLD)


func _schluessel_schliessen(ok: bool) -> void:
	_schluessel_antwort = _schluessel_eingabe.text.strip_edges() if ok else ""
	_schluessel_fertig.emit()


# --- Bausteine (wie oberflaeche.gd) ----------------------------------------------------------

func _tafel(eltern: Control) -> PanelContainer:
	var t := PanelContainer.new()
	var s := StyleBoxFlat.new()
	s.bg_color = Color(0.16, 0.11, 0.07, 0.9)
	s.border_color = Color(0.62, 0.48, 0.28)
	s.set_border_width_all(2)
	s.set_corner_radius_all(7)
	s.content_margin_left = 10
	s.content_margin_right = 10
	s.content_margin_top = 6
	s.content_margin_bottom = 6
	t.add_theme_stylebox_override("panel", s)
	t.mouse_filter = Control.MOUSE_FILTER_STOP  # Klicks auf die Tafel gehen nicht in die Welt
	eltern.add_child(t)
	return t


func _label(text: String, groesse: int, farbe: Color) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", groesse)
	l.add_theme_color_override("font_color", farbe)
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	return l


func _knopf(eltern: Control, text: String, hinweis: String, aktion: Callable) -> Button:
	var b := Button.new()
	b.text = text
	b.tooltip_text = hinweis
	b.focus_mode = Control.FOCUS_NONE  # sonst löst die Leertaste den zuletzt geklickten Knopf aus
	b.add_theme_font_size_override("font_size", 16)
	var normal := StyleBoxFlat.new()
	normal.bg_color = Color(0.3, 0.21, 0.13)
	normal.set_corner_radius_all(5)
	normal.content_margin_left = 10
	normal.content_margin_right = 10
	normal.content_margin_top = 3
	normal.content_margin_bottom = 3
	var drueber := normal.duplicate()
	drueber.bg_color = Color(0.42, 0.3, 0.17)
	var gedrueckt := normal.duplicate()
	gedrueckt.bg_color = Color(0.22, 0.15, 0.09)
	b.add_theme_stylebox_override("normal", normal)
	b.add_theme_stylebox_override("hover", drueber)
	b.add_theme_stylebox_override("pressed", gedrueckt)
	b.add_theme_stylebox_override("disabled", gedrueckt)
	b.add_theme_color_override("font_color", HELL)
	b.add_theme_color_override("font_hover_color", Color(1, 1, 1))
	b.pressed.connect(aktion)
	eltern.add_child(b)
	return b
