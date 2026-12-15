extends CanvasLayer
## Leisten wie im Zielbild: oben Zeit, Bewohner und Vorräte; unten Verbindungsstatus.
## Liste und Profil der Bewohner links: personen.gd; rechts die Reiter (Ereignisse …): reiter.gd.

signal liste_umschalten  # Klick auf die Bewohnerzahl

const GOLD := Color(0.86, 0.7, 0.42)
const HELL := Color(0.98, 0.93, 0.82)

var _zeit: Label
var _leute: Label
var _vorrat: Label
var _status: Label
var _lager := {}


func _ready() -> void:
	var wurzel := Control.new()
	wurzel.set_anchors_preset(Control.PRESET_FULL_RECT)
	wurzel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(wurzel)

	# oben
	var oben := HBoxContainer.new()
	oben.position = Vector2(14, 12)
	oben.add_theme_constant_override("separation", 10)
	wurzel.add_child(oben)
	_zeit = _tafel_text(oben, "–", 290)
	_leute = _tafel_text(oben, "–", 150)
	var kachel: PanelContainer = _leute.get_parent()
	kachel.mouse_filter = Control.MOUSE_FILTER_STOP
	kachel.tooltip_text = "Bewohnerliste (Tab)"
	kachel.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	kachel.gui_input.connect(func(e):
		if e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT:
			liste_umschalten.emit())
	_vorrat = _tafel_text(oben, "–", 380)

	# unten: Verbindung und Bedienung
	_status = _label("", 15, HELL)
	_status.autowrap_mode = TextServer.AUTOWRAP_OFF
	_status.anchor_top = 1.0
	_status.anchor_bottom = 1.0
	_status.offset_top = -86  # darunter die Steuerleiste (bedienung.gd)
	_status.offset_left = 16
	_status.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.7))
	_status.add_theme_constant_override("outline_size", 6)
	wurzel.add_child(_status)


func _stil() -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = Color(0.16, 0.11, 0.07, 0.86)
	s.border_color = Color(0.62, 0.48, 0.28)
	s.set_border_width_all(2)
	s.set_corner_radius_all(7)
	s.content_margin_left = 14
	s.content_margin_right = 14
	s.content_margin_top = 8
	s.content_margin_bottom = 8
	return s


func _tafel(eltern: Control) -> PanelContainer:
	var t := PanelContainer.new()
	t.add_theme_stylebox_override("panel", _stil())
	t.mouse_filter = Control.MOUSE_FILTER_IGNORE
	eltern.add_child(t)
	return t


func _label(text: String, groesse: int, farbe: Color) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", groesse)
	l.add_theme_color_override("font_color", farbe)
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	return l


func _tafel_text(eltern: Control, text: String, breite: int) -> Label:
	var t := _tafel(eltern)
	t.custom_minimum_size = Vector2(breite, 0)
	var l := _label(text, 19, HELL)
	l.autowrap_mode = TextServer.AUTOWRAP_OFF
	t.add_child(l)
	return l


## Tempo und Pause zeigt die Steuerleiste (bedienung.gd). `lager` leer = das letzte behalten.
func status_zeigen(status: Dictionary, lager := {}) -> void:
	if not lager.is_empty():
		_lager = lager
	lager = _lager
	_zeit.text = String(status.get("zeit", "–"))
	_leute.text = "☰ Bewohner: %d" % int(status.get("lebend", 0))
	if int(status.get("verstorben", 0)) > 0:
		_leute.text += "  † %d" % int(status["verstorben"])
	_vorrat.text = "Nahrung %d · Holz %d · Stein %d" % [
		int(lager.get("nahrung", 0)), int(lager.get("holz", 0)), int(lager.get("stein", 0))]
	if float(lager.get("werkzeug", 0.0)) >= 0.05:
		_vorrat.text += " · Werkzeug %s" % _zahl(float(lager["werkzeug"]))


static func _zahl(x: float) -> String:
	return str(int(x)) if is_equal_approx(x, roundf(x)) else "%.1f" % x


func verbindung(text: String) -> void:
	_status.text = text

