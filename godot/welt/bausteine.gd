extends RefCounted
## Gemeinsame Bausteine der Leisten: Tafel (Holzrahmen), Text, Knopf, Balken.

const GOLD := Color(0.86, 0.7, 0.42)
const HELL := Color(0.98, 0.93, 0.82)
const LEISE := Color(0.82, 0.76, 0.64)


## `rand`: Innenabstand links/rechts (oben/unten 6). Fängt Klicks ab, damit sie nicht in die Welt gehen.
static func tafel(eltern: Control, rand := 10) -> PanelContainer:
	var t := PanelContainer.new()
	var s := StyleBoxFlat.new()
	s.bg_color = Color(0.16, 0.11, 0.07, 0.9)
	s.border_color = Color(0.62, 0.48, 0.28)
	s.set_border_width_all(2)
	s.set_corner_radius_all(7)
	s.content_margin_left = rand
	s.content_margin_right = rand
	s.content_margin_top = 6
	s.content_margin_bottom = 6
	t.add_theme_stylebox_override("panel", s)
	t.mouse_filter = Control.MOUSE_FILTER_STOP
	eltern.add_child(t)
	return t


static func label(text: String, groesse: int, farbe: Color) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", groesse)
	l.add_theme_color_override("font_color", farbe)
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	return l


## `flach`: ohne Hintergrund, nur beim Überfahren hell (Namen in Listen).
static func knopf(eltern: Control, text: String, hinweis: String, aktion: Callable, groesse := 16, flach := false) -> Button:
	var b := Button.new()
	b.text = text
	b.tooltip_text = hinweis
	b.focus_mode = Control.FOCUS_NONE  # sonst löst die Leertaste den zuletzt geklickten Knopf aus
	b.add_theme_font_size_override("font_size", groesse)
	var normal := StyleBoxFlat.new()
	normal.bg_color = Color(0.3, 0.21, 0.13, 0.0 if flach else 1.0)
	normal.set_corner_radius_all(5)
	normal.content_margin_left = 4 if flach else 10
	normal.content_margin_right = 4 if flach else 10
	normal.content_margin_top = 2 if flach else 3
	normal.content_margin_bottom = 2 if flach else 3
	var drueber := normal.duplicate()
	drueber.bg_color = Color(0.42, 0.3, 0.17, 0.7 if flach else 1.0)
	var gedrueckt := normal.duplicate()
	gedrueckt.bg_color = Color(0.22, 0.15, 0.09)
	b.add_theme_stylebox_override("normal", normal)
	b.add_theme_stylebox_override("hover", drueber)
	b.add_theme_stylebox_override("pressed", gedrueckt)
	b.add_theme_stylebox_override("disabled", gedrueckt)
	b.add_theme_color_override("font_color", GOLD if flach else HELL)
	b.add_theme_color_override("font_hover_color", Color(1, 1, 1))
	if flach:
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
	b.pressed.connect(aktion)
	eltern.add_child(b)
	return b


static func balken(breite: float, hoehe: float) -> ProgressBar:
	var p := ProgressBar.new()
	p.custom_minimum_size = Vector2(breite, hoehe)
	p.show_percentage = false
	p.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return p


## Füllfarbe nach Stand: grün > 60, gelb > 25, sonst rot. `fest`: immer diese Farbe.
static func balken_faerben(p: ProgressBar, wert: float, fest := Color(0, 0, 0, 0)) -> void:
	var farbe := fest if fest.a > 0.0 else (Color(0.45, 0.7, 0.3) if wert > 60 else (Color(0.9, 0.7, 0.25) if wert > 25 else Color(0.85, 0.3, 0.22)))
	if p.has_meta("farbe") and p.get_meta("farbe") == farbe:
		return
	p.set_meta("farbe", farbe)
	var fuell := StyleBoxFlat.new()
	fuell.bg_color = farbe
	fuell.set_corner_radius_all(4)
	p.add_theme_stylebox_override("fill", fuell)


static func zahl(x: float) -> String:
	return str(int(x)) if is_equal_approx(x, roundf(x)) else ("%.1f" % x).replace(".", ",")


## ±0,40 wie in der 2D-Ansicht
static func vorzeichen(w: float) -> String:
	return ("+" if w > 0.0 else ("−" if w < 0.0 else "±")) + ("%.2f" % absf(w)).replace(".", ",")
