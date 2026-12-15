extends CanvasLayer
## Rechte Tafel mit den Reitern der 2D-Ansicht (app.js):
## Ereignisse – Filter nach Art, nur der Ausgewählte, ältere nachladen, Klick wählt den Bewohner;
##   darunter kurz die geltenden Dorfregeln und angekündigte Versammlungen.
## Statistik – Verlaufsdiagramme (diagramm.gd) mit gemeinsamem Fadenkreuz.
## Gesellschaft – Regeln, Versammlungen, Gebäude, Beziehungsnetz, Ansehen und Habe.
## KI – Budget (änderbar), Kosten, Anfragen, Modelle.
## Mit „–“ zusammenklappen; Reiter, Filter und Klappzustand merkt sich user://bedienung.cfg [reiter].

signal waehlen(id: int, zentrieren: bool)

const B := preload("res://welt/bausteine.gd")
const Diagramm := preload("res://welt/diagramm.gd")
const ABLAGE := "user://bedienung.cfg"
const BREITE := 400.0
const INNEN := BREITE - 28.0 - 14.0  # ohne Rand und Rollbalken
const SEITE := 50
const MAX_EREIGNISSE := 200
const REITER := [["ereignisse", "Ereignisse"], ["statistik", "Statistik"], ["gesellschaft", "Gesellschaft"], ["ki", "KI"]]
## Filter fürs Protokoll: Name → Ereignisarten (leer = alle) – wie KATEGORIEN in app.js
const KATEGORIEN := {
	"Alle": [],
	"Leben & Tod": ["tod", "geburtstag", "geburt"],
	"Familie": ["partnerschaft", "schwanger", "geburt"],
	"Gespräche & Meinungen": ["gespraech", "meinung"],
	"Ziele": ["ziel"],
	"Austausch": ["nehmen", "ablegen", "geben", "tausch", "heimlich", "aufbewahren"],
	"Gemeinschaft": ["versammlung", "regel"],
	"Gesundheit": ["krankheit", "unfall", "beduerfnis"],
	"Bauen": ["bau", "einbruch", "werkzeug"],
	"Wirtschaft": ["feld", "ernte", "vorrat"],
	"Eingriffe": ["eingriff", "lage"],
	"Kalender": ["jahreszeit", "neues_jahr", "welt_erschaffen"],
}
const FARBE_ART := {
	"tod": Color("#f0a090"), "eingriff": Color("#f0d08a"), "lage": Color("#f0d08a"),
	"unfall": Color("#cfe3a8"), "krankheit": Color("#cfe3a8"), "gespraech": Color("#d6e4f5"), "ziel": Color("#f0dfb0"),
}
const DIAGRAMME := [
	{"titel": "Bevölkerung", "reihen": [["lebend", "lebend"], ["verstorben", "verstorben"]], "ganz": true},
	{"titel": "Nahrung im Lager (Portionen)", "reihen": [["nahrung", "Nahrung"]]},
	{"titel": "Holz und Stein im Lager", "reihen": [["holz", "Holz"], ["stein", "Stein"]]},
	{"titel": "Zustand im Schnitt (0–100)", "max": 100, "reihen": [["gesundheit", "Gesundheit"], ["saettigung", "Sättigung"], ["durst", "Durst"]]},
	{"titel": "Kranke", "reihen": [["kranke", "Kranke"]], "ganz": true},
	{"titel": "Zusammenleben (0–100, 50 = neutral)", "max": 100, "reihen": [["stimmung", "Zuneigung"], ["vertrauen100", "Vertrauen"], ["ungleichheit100", "Ungleichheit"]]},
	{"titel": "Eigene Habe aller Bewohner", "reihen": [["habe_nahrung", "Nahrung"], ["habe_holz", "Holz"], ["habe_stein", "Stein"]]},
	{"titel": "Dorfregeln und Gruppen", "reihen": [["regeln", "Regeln"], ["gruppen", "Gruppen"]], "ganz": true},
	{"titel": "Familien", "reihen": [["paare", "Paare"], ["kinder", "Kinder unter 14"], ["schwangere", "Schwangere"]], "ganz": true},
	{"titel": "Alter und Können", "reihen": [["alter_schnitt", "Alter im Schnitt"], ["koennen100", "Können (0–100)"]]},
]
const WAREN := {"nahrung": "Nahrung", "holz": "Holz", "stein": "Stein", "werkzeug": "Werkzeug"}
const STAND := {"angekuendigt": "angekündigt", "laeuft": "läuft", "beendet": "beendet", "ausgefallen": "fiel aus", "abgesagt": "abgesagt"}
const ZWECK := {"tagesplan": "Tagespläne", "gespraech": "Gespräche", "rueckblick": "Rückblicke", "anlass": "Anlässe",
	"tausch": "Tauschangebote", "versammlung": "Versammlungen", "test": "Tests"}
const KEINE_KI := "regeln"
const GUT := Color(0.55, 0.8, 0.4)
const SCHLECHT := Color(0.9, 0.42, 0.35)

var bedienung: Node  # HTTP mit Zugangsschlüssel und Meldungen (bedienung.gd)
var leute := {}  # Bewohner-id → letzter Datensatz aus dem Takt (bewohner.gd)

var _reiter := "ereignisse"
var _zu := false
var _kategorie := "Alle"
var _nur_auswahl := false
var _auswahl := -1
var _tick := 0
var _tempo := 0.0
var _bauten := {}

var _tafel: PanelContainer
var _knoepfe := {}  # Reiter → Button
var _klappe: Button
var _seiten := {}  # Reiter → VBoxContainer
var _rollen := {}  # Reiter → ScrollContainer

# Ereignisse
var _liste: VBoxContainer
var _leer: Label
var _aeltere: Button
var _aelteste_id := -1
var _neueste_id := -1
var _laden_nummer := 0
var _regeln_kurz: PanelContainer
var _regeln_kopf: Label
var _regeln_text: Label
var _regeln_mehr: Label
var _regeln_offen := false  # Dorfregeln unter den Ereignissen aufgeklappt
const REGELN_ZEILEN := 14  # aufgeklappt höchstens so viele Zeilen, der Rest steht unter Gesellschaft

# Statistik
var _punkte: Array = []
var _eingriffe: Array = []
var _diagramme: Array[Control] = []
var _stat_zustand := {"tick": -1, "quelle": null}
var _stat_hinweis: Label
var _stat_zeit := -100.0
var _stat_tag := -1
var _stat_laeuft := false

# Gesellschaft
var _ges_box: VBoxContainer
var _ges_daten := {}
var _regeln_daten := {}
var _ges_zeit := -100.0
var _ges_laeuft := false
var _offene_versammlungen := {}
var _alte_regeln_offen := false

# KI
var _ki_box: VBoxContainer
var _budget_gesamt: LineEdit
var _budget_monat: LineEdit
var _budget_fehler: Label
var _ki_zeit := -100.0
var _ki_laeuft := false


func _ready() -> void:
	var ablage := ConfigFile.new()
	if ablage.load(ABLAGE) == OK:
		_reiter = String(ablage.get_value("reiter", "offen", "ereignisse"))
		_zu = bool(ablage.get_value("reiter", "zu", false))
		_kategorie = String(ablage.get_value("reiter", "kategorie", "Alle"))
		_nur_auswahl = bool(ablage.get_value("reiter", "nur_auswahl", false))
		_regeln_offen = bool(ablage.get_value("reiter", "regeln_offen", false))
	if not KATEGORIEN.has(_kategorie):
		_kategorie = "Alle"
	if not _reiter in ["ereignisse", "statistik", "gesellschaft", "ki"]:
		_reiter = "ereignisse"
	var wurzel := Control.new()
	wurzel.set_anchors_preset(Control.PRESET_FULL_RECT)
	wurzel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(wurzel)
	_tafel = B.tafel(wurzel, 12)
	_tafel.anchor_left = 1.0
	_tafel.anchor_right = 1.0
	_tafel.offset_left = -BREITE - 14
	_tafel.offset_right = -14
	_tafel.offset_top = 12
	_tafel.custom_minimum_size.x = BREITE
	_tafel.grow_horizontal = Control.GROW_DIRECTION_BEGIN  # zu breiter Inhalt wächst nach links, nicht aus dem Bild
	var spalte := VBoxContainer.new()
	spalte.add_theme_constant_override("separation", 6)
	_tafel.add_child(spalte)
	var kopf := HBoxContainer.new()
	kopf.add_theme_constant_override("separation", 3)
	spalte.add_child(kopf)
	for r in REITER:
		var k := B.knopf(kopf, r[1], "", _reiter_zeigen.bind(r[0]), 14)
		for stil in ["normal", "hover", "pressed", "disabled"]:
			var sb: StyleBoxFlat = k.get_theme_stylebox(stil).duplicate()
			sb.content_margin_left = 7
			sb.content_margin_right = 7
			k.add_theme_stylebox_override(stil, sb)
		k.add_theme_stylebox_override("hover_pressed", k.get_theme_stylebox("pressed"))
		k.toggle_mode = true
		k.add_theme_color_override("font_pressed_color", B.GOLD)
		k.add_theme_color_override("font_hover_pressed_color", B.GOLD)
		_knoepfe[r[0]] = k
	var luecke := Control.new()
	luecke.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	kopf.add_child(luecke)
	_klappe = B.knopf(kopf, "–", "Tafel zusammenklappen", _klappen, 14)
	_klappe.custom_minimum_size.x = 26
	_ereignisse_bauen(spalte)
	_statistik_bauen(spalte)
	_gesellschaft_bauen(spalte)
	_ki_bauen(spalte)
	_anzeigen()


func _merken(schluessel: String, wert) -> void:
	var ablage := ConfigFile.new()
	ablage.load(ABLAGE)
	ablage.set_value("reiter", schluessel, wert)
	ablage.save(ABLAGE)


func _seite(spalte: Control, name: String) -> VBoxContainer:
	var s := VBoxContainer.new()
	s.add_theme_constant_override("separation", 6)
	spalte.add_child(s)
	_seiten[name] = s
	var r := ScrollContainer.new()
	r.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_rollen[name] = r
	return s


func _innen(r: ScrollContainer) -> VBoxContainer:
	var v := VBoxContainer.new()
	v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	v.add_theme_constant_override("separation", 4)
	r.add_child(v)
	return v


func _reiter_zeigen(name: String) -> void:
	if name == _reiter and not _zu:
		_anzeigen()  # Knopf bleibt gedrückt
		return
	_reiter = name
	_zu = false
	_merken("offen", _reiter)
	_merken("zu", _zu)
	_anzeigen()
	_laden_was_offen(true)


func _klappen() -> void:
	_zu = not _zu
	_merken("zu", _zu)
	_anzeigen()
	_laden_was_offen(true)


func _anzeigen() -> void:
	for name in _seiten:
		_seiten[name].visible = not _zu and name == _reiter
		_knoepfe[name].set_pressed_no_signal(not _zu and name == _reiter)
	_klappe.text = "+" if _zu else "–"
	_klappe.tooltip_text = "Tafel aufklappen" if _zu else "Tafel zusammenklappen"


func _laden_was_offen(sofort: bool) -> void:
	if _zu:
		return
	match _reiter:
		"statistik":
			_statistik_laden(sofort)
		"gesellschaft":
			_gesellschaft_laden()
		"ki":
			_ki_laden()


## Platz zwischen Tafelkopf und God-Mode-Leiste
func _hoehe_frei() -> float:
	return maxf(200.0, get_viewport().get_visible_rect().size.y - 12.0 - 84.0)


func _process(_delta: float) -> void:
	if not _zu:
		var r: ScrollContainer = _rollen[_reiter]
		var inhalt: Control = r.get_child(0)
		var rest := _tafel.get_combined_minimum_size().y - r.custom_minimum_size.y
		var platz := _hoehe_frei() - rest
		if _reiter == "ereignisse":
			platz = maxf(140.0, platz * 0.55)  # Zielbild: die Ereignisse lassen der Welt Platz
		var h := clampf(inhalt.get_combined_minimum_size().y, 40.0, maxf(40.0, platz))
		if not is_equal_approx(r.custom_minimum_size.y, h):
			r.custom_minimum_size.y = h
	if _tafel.size.y > _tafel.get_combined_minimum_size().y + 0.5:
		_tafel.size.y = 0.0  # schrumpft auf den Inhalt
	var jetzt := Time.get_ticks_msec() / 1000.0
	if not _zu and _reiter == "ki" and jetzt - _ki_zeit > 3.0:
		_ki_laden()
	elif jetzt - _ki_zeit > 10.0:
		_ki_laden()  # für die Kosten im Reiterknopf
	if not _zu and _reiter == "gesellschaft" and jetzt - _ges_zeit > 5.0:
		_gesellschaft_laden()


# --- Anschluss an welt.gd --------------------------------------------------------------------

## Jede Nachricht von /api/live: „hallo“ lädt das Protokoll neu, „takt“ bringt neue Ereignisse.
func takt(n: Dictionary, hallo: bool) -> void:
	var status: Dictionary = n.get("status", {})
	_tick = int(status.get("tick", _tick))
	_tempo = 0.0 if status.get("pausiert", false) else float(status.get("tempo", 0.0))
	if n.get("bauten") is Dictionary:
		_bauten = n["bauten"]
	var neue: Array = n.get("ereignisse", [])
	if hallo:
		_protokoll_laden()
	else:
		_neue_ereignisse(neue)
	var eingriff := false
	var gemeinschaft := false
	for e in neue:
		eingriff = eingriff or String(e.get("art", "")) == "eingriff"
		gemeinschaft = gemeinschaft or String(e.get("art", "")) in ["versammlung", "regel", "bau"]
	if not _zu and _reiter == "statistik":
		_statistik_laden(eingriff)
	if not _zu and _reiter == "gesellschaft" and gemeinschaft:
		_gesellschaft_laden()


func auswahl_setzen(id: int) -> void:
	if id == _auswahl:
		return
	_auswahl = id
	if _nur_auswahl:
		_protokoll_laden()


## Aus GET /api/regeln (holt welt.gd): kurz unter den Ereignissen, ausführlich unter Gesellschaft.
func regeln_zeigen(g: Dictionary) -> void:
	_regeln_daten = g
	_regeln_kurz_fuellen()
	if not _ges_daten.is_empty() and _seiten["gesellschaft"].visible:
		_gesellschaft_fuellen()


## Dorfregeln unter den Ereignissen: eingeklappt eine Zeile („▸ Dorfregeln: 13 · ◆ Versammlung“),
## aufgeklappt angekündigte Versammlungen (zuerst, damit sie nie abgeschnitten werden) und die
## Regeln, höchstens REGELN_ZEILEN Zeilen.
func _regeln_kurz_fuellen() -> void:
	var zeilen: Array[String] = []
	var anzahl := 0
	var versammlung := false
	for v in _regeln_daten.get("versammlungen", []):
		var stand := String(v.get("stand", ""))
		if stand == "angekuendigt" or stand == "laeuft":
			versammlung = true
			var wann := "läuft gerade" if stand == "laeuft" else String(v.get("beginn", ""))
			zeilen.append("◆ Versammlung (%s, %s): %s" % [String(v.get("ort", "")), wann, String(v.get("anliegen", ""))])
	for r in _regeln_daten.get("regeln", []):
		if r.get("aufgehoben") == null:
			anzahl += 1
			zeilen.append("%d. %s" % [int(r.get("id", 0)), String(r.get("text", ""))])
	_regeln_kurz.visible = not zeilen.is_empty()
	var kopf := ("▾ " if _regeln_offen else "▸ ") + "Dorfregeln: %d" % anzahl
	if versammlung and not _regeln_offen:
		kopf += " · ◆ Versammlung"
	_regeln_kopf.text = kopf
	_regeln_text.text = "\n".join(zeilen)
	_regeln_text.visible = _regeln_offen
	_regeln_mehr.visible = false
	if _regeln_offen:
		_regeln_mehr_pruefen.call_deferred()


## Erst nach dem Umbruch ist bekannt, ob Zeilen abgeschnitten sind.
func _regeln_mehr_pruefen() -> void:
	_regeln_mehr.visible = _regeln_offen and _regeln_text.get_line_count() > REGELN_ZEILEN


func _regeln_klappen() -> void:
	_regeln_offen = not _regeln_offen
	_merken("regeln_offen", _regeln_offen)
	_regeln_kurz_fuellen()


# --- Hilfen ----------------------------------------------------------------------------------

func _text(eltern: Control, text: String, groesse := 14, farbe := B.HELL) -> Label:
	var l := B.label(text, groesse, farbe)
	l.custom_minimum_size.x = INNEN
	eltern.add_child(l)
	return l


func _titel(eltern: Control, text: String) -> void:
	var l := _text(eltern, text, 17, B.GOLD)
	if eltern.get_child_count() > 1:
		l.custom_minimum_size.y = 30
		l.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM


func _zeile(eltern: Control, name: String, wert: String, hinweis := "") -> void:
	var z := HBoxContainer.new()
	z.tooltip_text = hinweis
	z.mouse_filter = Control.MOUSE_FILTER_PASS
	eltern.add_child(z)
	var n := B.label(name, 14, B.LEISE)
	n.autowrap_mode = TextServer.AUTOWRAP_OFF
	n.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	z.add_child(n)
	var w := B.label(wert, 14, B.HELL)
	w.autowrap_mode = TextServer.AUTOWRAP_OFF
	w.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	z.add_child(w)


## Klickbarer Bereich (rollt trotzdem mit dem Mausrad)
func _klickbar(c: Control, aktion: Callable, hinweis := "") -> void:
	c.mouse_filter = Control.MOUSE_FILTER_PASS
	c.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	c.tooltip_text = hinweis
	c.gui_input.connect(func(ev: InputEvent):
		if ev is InputEventMouseButton and ev.pressed and ev.button_index == MOUSE_BUTTON_LEFT:
			c.accept_event()
			aktion.call_deferred())  # Neuaufbau nicht mitten im eigenen Eingabe-Aufruf


func _leeren(c: Control) -> void:
	for k in c.get_children():
		c.remove_child(k)
		k.queue_free()


static func _dollar(w: float) -> String:
	return (("%.2f $" if w >= 1.0 else "%.4f $") % w).replace(".", ",")


static func _komma(x: float, stellen := 1) -> String:
	return (("%." + str(stellen) + "f") % x).replace(".", ",")


func _habe_text(h) -> String:
	var teile: Array[String] = []
	if h is Dictionary:
		for w in h:
			var m := float(h[w])
			teile.append("%s %s" % [_komma(m, 1 if m < 10.0 else 0), WAREN.get(w, w)])
	return ", ".join(teile) if not teile.is_empty() else "–"


func _name(id) -> String:
	if id == null or not leute.has(int(id)):
		return "?"
	return String(leute[int(id)].get("name", "?"))


static func _farbe(id: int) -> Color:
	# goldener Winkel wie farbeVon() in karte.js
	return Color.from_hsv(fmod(id * 137.508, 360.0) / 360.0, 0.5, 0.86)


# --- Ereignisse ------------------------------------------------------------------------------

func _ereignisse_bauen(spalte: Control) -> void:
	var s := _seite(spalte, "ereignisse")
	var filter := HBoxContainer.new()
	s.add_child(filter)
	var wahl := OptionButton.new()
	wahl.focus_mode = Control.FOCUS_NONE
	wahl.tooltip_text = "Ereignisse filtern"
	wahl.add_theme_font_size_override("font_size", 14)
	wahl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var i := 0
	for k in KATEGORIEN:
		wahl.add_item(k, i)
		if k == _kategorie:
			wahl.select(i)
		i += 1
	wahl.item_selected.connect(func(nr: int):
		_kategorie = KATEGORIEN.keys()[nr]
		_merken("kategorie", _kategorie)
		_protokoll_laden())
	filter.add_child(wahl)
	var nur := CheckBox.new()
	nur.text = "nur Auswahl"
	nur.tooltip_text = "Nur Ereignisse des ausgewählten Bewohners"
	nur.focus_mode = Control.FOCUS_NONE
	nur.button_pressed = _nur_auswahl
	nur.add_theme_font_size_override("font_size", 14)
	nur.add_theme_color_override("font_color", B.LEISE)
	nur.toggled.connect(func(an: bool):
		_nur_auswahl = an
		_merken("nur_auswahl", an)
		_protokoll_laden())
	filter.add_child(nur)
	var r: ScrollContainer = _rollen["ereignisse"]
	s.add_child(r)
	var v := _innen(r)
	_liste = VBoxContainer.new()
	_liste.add_theme_constant_override("separation", 5)
	v.add_child(_liste)
	_leer = _text(v, "Keine Ereignisse.", 14, B.LEISE)
	_leer.visible = false
	_aeltere = B.knopf(v, "Ältere laden", "", _aeltere_laden, 14)
	_aeltere.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	_aeltere.visible = false
	# darunter: geltende Dorfregeln und die nächste Versammlung (nur wenn es welche gibt),
	# eingeklappt nur eine Zeile – viele lange Regeln verdecken sonst das halbe Bild
	_regeln_kurz = B.tafel(s, 10)
	_regeln_kurz.mouse_filter = Control.MOUSE_FILTER_PASS
	_regeln_kurz.visible = false
	var rs := VBoxContainer.new()
	_regeln_kurz.add_child(rs)
	_regeln_kopf = B.label("▸ Dorfregeln", 16, B.GOLD)
	_regeln_kopf.custom_minimum_size.x = BREITE - 48
	rs.add_child(_regeln_kopf)
	_klickbar(_regeln_kopf, _regeln_klappen, "Dorfregeln auf- oder zuklappen")
	_regeln_text = B.label("", 14, B.HELL)
	_regeln_text.custom_minimum_size.x = BREITE - 48
	_regeln_text.max_lines_visible = REGELN_ZEILEN
	_regeln_text.visible = false
	rs.add_child(_regeln_text)
	_regeln_mehr = B.label("… alle Regeln unter Gesellschaft", 13, B.LEISE)
	_regeln_mehr.visible = false
	rs.add_child(_regeln_mehr)
	_klickbar(_regeln_mehr, _reiter_zeigen.bind("gesellschaft"), "Reiter Gesellschaft öffnen")


func _passt(e: Dictionary) -> bool:
	var arten: Array = KATEGORIEN[_kategorie]
	if not arten.is_empty() and not String(e.get("art", "")) in arten:
		return false
	if _nur_auswahl and _auswahl >= 0:
		for b in e.get("beteiligte", []):
			if int(b) == _auswahl:
				return true
		return false
	return true


func _eintrag(e: Dictionary) -> Control:
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 0)
	box.mouse_filter = Control.MOUSE_FILTER_PASS
	box.add_child(_breit(B.label(String(e.get("zeit", "")), 12, B.LEISE)))
	box.add_child(_breit(B.label(String(e.get("text", "")), 14, FARBE_ART.get(String(e.get("art", "")), B.HELL))))
	var bz := _beziehung_text(e)
	if bz != "":
		box.add_child(_breit(B.label(bz, 12, B.LEISE)))
	var beteiligte: Array = e.get("beteiligte", [])
	if not beteiligte.is_empty():
		_klickbar(box, func(): waehlen.emit(int(beteiligte[0]), true), "Klick: %s zeigen" % _name(beteiligte[0]))
	return box


func _breit(l: Label) -> Label:
	l.custom_minimum_size.x = INNEN
	return l


## Gespräch: wie es Zuneigung und Vertrauen je Richtung verschob (nur was sich änderte)
func _beziehung_text(e: Dictionary) -> String:
	var daten: Dictionary = e.get("daten", {}) if e.get("daten") is Dictionary else {}
	var teile: Array[String] = []
	for r in daten.get("beziehung", []):
		var werte: Array[String] = []
		for name in ["Zuneigung", "Vertrauen"]:
			var w := float(r.get(name.to_lower(), 0.0))
			if absf(w) >= 0.005:
				werte.append("%s %s" % [name, B.vorzeichen(w)])
		if not werte.is_empty():
			teile.append("%s → %s: %s" % [String(r.get("von_name", "")), String(r.get("ueber_name", "")), ", ".join(werte)])
	return " · ".join(teile)


func _protokoll_parameter() -> String:
	var teile: Array[String] = ["letzte=%d" % SEITE]
	for art in KATEGORIEN[_kategorie]:
		teile.append("art=" + String(art).uri_encode())
	if _nur_auswahl and _auswahl >= 0:
		teile.append("bewohner=%d" % _auswahl)
	return "&".join(teile)


func _protokoll_laden() -> void:
	if bedienung == null:
		return
	_laden_nummer += 1
	var nummer := _laden_nummer
	var a: Dictionary = await bedienung.anfrage("/api/protokoll?" + _protokoll_parameter(), HTTPClient.METHOD_GET)
	if nummer != _laden_nummer or not (a["daten"] is Array):
		return
	var liste: Array = a["daten"]
	_leeren(_liste)
	for i in range(liste.size() - 1, -1, -1):
		_liste.add_child(_eintrag(liste[i]))
	_aelteste_id = int(liste[0]["id"]) if not liste.is_empty() else -1
	_neueste_id = maxi(_neueste_id, int(liste[-1]["id"])) if not liste.is_empty() else _neueste_id
	_aeltere.visible = liste.size() >= SEITE
	_leer.visible = liste.is_empty()
	_rollen["ereignisse"].scroll_vertical = 0


func _aeltere_laden() -> void:
	if _aelteste_id < 0:
		return
	var nummer := _laden_nummer
	var a: Dictionary = await bedienung.anfrage("/api/protokoll?%s&vor_id=%d" % [_protokoll_parameter(), _aelteste_id], HTTPClient.METHOD_GET)
	if nummer != _laden_nummer or not (a["daten"] is Array):
		return
	var liste: Array = a["daten"]
	for i in range(liste.size() - 1, -1, -1):
		_liste.add_child(_eintrag(liste[i]))
	if not liste.is_empty():
		_aelteste_id = int(liste[0]["id"])
	_aeltere.visible = liste.size() >= SEITE


func _neue_ereignisse(liste: Array) -> void:
	for e in liste:
		var id := int(e.get("id", 0))
		if id <= _neueste_id:
			continue  # kam schon mit dem Protokoll
		_neueste_id = id
		if not _passt(e):
			continue
		var c := _eintrag(e)
		_liste.add_child(c)
		_liste.move_child(c, 0)
		_leer.visible = false
	while _liste.get_child_count() > MAX_EREIGNISSE:
		var k := _liste.get_child(_liste.get_child_count() - 1)
		_liste.remove_child(k)
		k.queue_free()
		_aeltere.visible = false  # die Lücke ließe sich nicht mehr schließen


# --- Statistik -------------------------------------------------------------------------------

func _statistik_bauen(spalte: Control) -> void:
	var s := _seite(spalte, "statistik")
	_stat_hinweis = B.label("", 13, B.LEISE)
	s.add_child(_stat_hinweis)
	var r: ScrollContainer = _rollen["statistik"]
	s.add_child(r)
	var v := _innen(r)
	v.add_theme_constant_override("separation", 10)
	for d in DIAGRAMME:
		var g: Control = Diagramm.new()
		g.einrichten(d, INNEN)
		g.punkte = _punkte
		g.eingriffe = _eingriffe
		g.zustand = _stat_zustand
		g.zeigen.connect(_fadenkreuz)
		v.add_child(g)
		_diagramme.append(g)


func _fadenkreuz(tick: int, quelle: Control) -> void:
	if tick < 0 and _stat_zustand["quelle"] != quelle:
		return  # Maus hat schon das nächste Diagramm erreicht
	_stat_zustand["tick"] = tick
	_stat_zustand["quelle"] = quelle
	for g in _diagramme:
		g.queue_redraw()


## Abgeleitete Reihen wie ableiten() in statistik.js
static func _ableiten(p: Dictionary) -> Dictionary:
	if p.has("zuneigung"):
		p["stimmung"] = roundf((float(p["zuneigung"]) + 1.0) * 50.0)
	if p.has("vertrauen"):
		p["vertrauen100"] = roundf((float(p["vertrauen"]) + 1.0) * 50.0)
	if p.has("ungleichheit"):
		p["ungleichheit100"] = roundf(float(p["ungleichheit"]) * 100.0)
	if p.has("koennen"):
		p["koennen100"] = roundf(float(p["koennen"]) * 100.0)
	return p


## Höchstens alle 2 s und nur, wenn ein neuer Tag begonnen hat (oder sofort beim Öffnen).
func _statistik_laden(sofort := false) -> void:
	var tag := _tick / 24
	var jetzt := Time.get_ticks_msec() / 1000.0
	if _stat_laeuft or bedienung == null or (not sofort and (tag == _stat_tag or jetzt - _stat_zeit < 2.0)):
		return
	_stat_zeit = jetzt
	_stat_tag = tag
	_stat_laeuft = true
	var a: Dictionary = await bedienung.anfrage("/api/statistik", HTTPClient.METHOD_GET)
	_stat_laeuft = false
	var d = a["daten"]
	if not (d is Dictionary):
		_stat_hinweis.text = bedienung.fehlertext(a, "Statistik nicht verfügbar.")
		return
	_punkte.clear()
	for p in d.get("punkte", []):
		_punkte.append(_ableiten(p))
	_eingriffe.clear()
	_eingriffe.append_array(d.get("eingriffe", []))
	_stat_hinweis.text = ("%d Punkte (ausgedünnt)" if d.get("ausgeduennt", false) else "%d Tage") % _punkte.size()
	_stat_hinweis.text += " · Maus über ein Diagramm zeigt die Werte"
	for g in _diagramme:
		g.queue_redraw()


# --- Gesellschaft ----------------------------------------------------------------------------

func _gesellschaft_bauen(spalte: Control) -> void:
	var s := _seite(spalte, "gesellschaft")
	var r: ScrollContainer = _rollen["gesellschaft"]
	s.add_child(r)
	_ges_box = _innen(r)
	_text(_ges_box, "Lädt …", 14, B.LEISE)


func _gesellschaft_laden() -> void:
	if _ges_laeuft or bedienung == null:
		return
	_ges_laeuft = true
	_ges_zeit = Time.get_ticks_msec() / 1000.0
	var a: Dictionary = await bedienung.anfrage("/api/gesellschaft", HTTPClient.METHOD_GET)
	if _regeln_daten.is_empty():
		var r: Dictionary = await bedienung.anfrage("/api/regeln", HTTPClient.METHOD_GET)
		if r["daten"] is Dictionary:
			_regeln_daten = r["daten"]
	_ges_laeuft = false
	if a["daten"] is Dictionary:
		_ges_daten = a["daten"]
		_gesellschaft_fuellen()


func _gesellschaft_fuellen() -> void:
	var r: ScrollContainer = _rollen["gesellschaft"]
	var rollen := r.scroll_vertical
	_leeren(_ges_box)
	var g := _ges_daten
	# Dorfregeln
	_titel(_ges_box, "Dorfregeln")
	var aktiv: Array = []
	var alt: Array = []
	for x in _regeln_daten.get("regeln", []):
		if x.get("aufgehoben") != null:
			alt.append(x)
		else:
			aktiv.append(x)
	if aktiv.is_empty():
		_text(_ges_box, "Noch keine. Jeder kann eine Versammlung einberufen und eine vorschlagen.", 14, B.LEISE)
	for x in aktiv:
		_text(_ges_box, "%d. %s – seit %s%s" % [int(x["id"]), String(x["text"]), String(x["seit"]),
			(", von " + String(x["von"])) if x.get("von") != null else ""])
	if not alt.is_empty():
		var k := _text(_ges_box, ("▾ " if _alte_regeln_offen else "▸ ") + "%d aufgehoben" % alt.size(), 14, B.LEISE)
		_klickbar(k, func():
			_alte_regeln_offen = not _alte_regeln_offen
			_gesellschaft_fuellen())
		if _alte_regeln_offen:
			for x in alt:
				_text(_ges_box, "%d. %s – bis %s" % [int(x["id"]), String(x["text"]), String(x["aufgehoben"])], 13, B.LEISE)
	# Versammlungen (neueste zuerst, aufklappbar)
	_titel(_ges_box, "Versammlungen")
	var versammlungen: Array = _regeln_daten.get("versammlungen", [])
	if versammlungen.is_empty():
		_text(_ges_box, "Noch keine.", 14, B.LEISE)
	for i in range(versammlungen.size() - 1, -1, -1):
		var v: Dictionary = versammlungen[i]
		var vid := int(v.get("id", i))
		var offen: bool = _offene_versammlungen.get(vid, false)
		var kopf := VBoxContainer.new()
		kopf.add_theme_constant_override("separation", 0)
		_ges_box.add_child(kopf)
		_text(kopf, ("▾ " if offen else "▸ ") + String(v.get("anliegen", "")), 14, B.HELL)
		var teilnehmer: Array = v.get("teilnehmer", [])
		_text(kopf, "%s · %s · %s · %s%s" % [String(v.get("beginn", "")), String(v.get("ort", "")), String(v.get("einberufer", "")),
			STAND.get(String(v.get("stand", "")), String(v.get("stand", ""))),
			(" · %d da" % teilnehmer.size()) if not teilnehmer.is_empty() else ""], 12, B.LEISE)
		_klickbar(kopf, func():
			_offene_versammlungen[vid] = not _offene_versammlungen.get(vid, false)
			_gesellschaft_fuellen(), "Reden zeigen")
		if offen:
			for rede in v.get("reden", []):
				_text(_ges_box, "%s: „%s“" % [String(rede.get("name", "")), String(rede.get("text", ""))], 13)
			if String(v.get("ergebnis", "")) != "":
				_text(_ges_box, String(v["ergebnis"]), 13, B.LEISE)
	# Gebäude
	_titel(_ges_box, "Gebäude")
	_gebaeude_fuellen()
	# Beziehungen
	_titel(_ges_box, "Beziehungen")
	var netz := Control.new()
	netz.custom_minimum_size = Vector2(INNEN, 270)
	netz.mouse_filter = Control.MOUSE_FILTER_PASS
	netz.draw.connect(_netz_zeichnen.bind(netz))
	netz.gui_input.connect(_netz_klick.bind(netz))
	_ges_box.add_child(netz)
	_text(_ges_box, "Linie = was zwei voneinander halten (Schnitt beider Seiten): grün mögen sich, rot mögen sich nicht; dicker = stärker. Klick auf einen Namen wählt ihn.", 12, B.LEISE)
	var gruppen: Array = g.get("gruppen", [])
	var groessen: Array[String] = []
	for x in gruppen:
		groessen.append(str(x.size()))
	_zeile(_ges_box, "Gruppen", (", ".join(groessen) + " Personen") if not gruppen.is_empty() else "keine",
		"Wer sich gegenseitig mag (beide > 0,2), zusammenhängend")
	# Ansehen und Habe
	_titel(_ges_box, "Ansehen und Habe")
	_zeile(_ges_box, "Ungleichheit der Habe", _komma(float(g.get("ungleichheit", 0.0)), 2), "Gini: 0 = alle gleich, 1 = einer hat alles")
	_zeile(_ges_box, "Gemeinsames Lager", _habe_text(g.get("lager", {})))
	var tabelle := GridContainer.new()
	tabelle.columns = 5
	tabelle.add_theme_constant_override("h_separation", 8)
	tabelle.add_theme_constant_override("v_separation", 1)
	_ges_box.add_child(tabelle)
	for k in [["Name", ""], ["Ansehen", "Was die anderen im Schnitt von ihm halten"], ["Vertr.", "Vertrauen"], ["Habe", ""], ["Gr.", "Gruppe"]]:
		var l := B.label(k[0], 12, B.GOLD)
		l.autowrap_mode = TextServer.AUTOWRAP_OFF
		l.tooltip_text = k[1]
		l.mouse_filter = Control.MOUSE_FILTER_PASS
		tabelle.add_child(l)
	for b in g.get("bewohner", []):
		var id := int(b.get("id", -1))
		var knopf := B.knopf(tabelle, String(b.get("name", "?")), "Auswählen", func(): waehlen.emit(id, true), 13, true)
		knopf.mouse_filter = Control.MOUSE_FILTER_PASS
		var kennen := int(b.get("kennen", 0)) > 0
		var z := float(b.get("zuneigung", 0.0))
		for wert in [[B.vorzeichen(z) if kennen else "–", GUT if z > 0.1 else (SCHLECHT if z < -0.1 else B.HELL)],
				[B.vorzeichen(float(b.get("vertrauen", 0.0))) if kennen else "–", B.HELL]]:
			var l := B.label(wert[0], 13, wert[1])
			l.autowrap_mode = TextServer.AUTOWRAP_OFF
			tabelle.add_child(l)
		var habe := B.label(_habe_text(b.get("habe", {})), 13, B.HELL)
		habe.custom_minimum_size.x = 120
		habe.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		tabelle.add_child(habe)
		var gr := B.label(str(int(b["gruppe"])) if b.get("gruppe") != null else "", 13, B.LEISE)
		gr.autowrap_mode = TextServer.AUTOWRAP_OFF
		tabelle.add_child(gr)
	# Rollstand halten (der neue Inhalt ist erst im nächsten Bild vermessen)
	await get_tree().process_frame
	r.scroll_vertical = rollen


func _gebaeude_fuellen() -> void:
	if _bauten.is_empty():
		_text(_ges_box, "Noch keine.", 14, B.LEISE)
		return
	for id in _bauten:
		var o: Dictionary = _bauten[id]
		var fortschritt := float(o.get("fortschritt", 1.0))
		_text(_ges_box, "%s  ·  %s · %s" % [String(o.get("name", "?")), String(o.get("art", "")),
			("im Bau %d %%" % int(fortschritt * 100.0)) if fortschritt < 1.0 else "fertig"], 14)
		var besitzer: Array = o.get("besitzer", [])
		var namen: Array[String] = []
		for b in besitzer:
			namen.append(_name(b))
		var zeilen: Array[String] = [("gehört " + ", ".join(namen)) if not namen.is_empty() else "gehört allen"]
		if o.get("verschlossen", false):
			zeilen[0] += " · verschlossen"
		var schlaefer: Array[String] = []
		for bid in leute:
			var b: Dictionary = leute[bid]
			if b.get("lebendig", true) and b.get("schlafplatz") != null and str(int(b["schlafplatz"])) == str(id):
				schlaefer.append(String(b.get("name", "?")))
		if not schlaefer.is_empty():
			zeilen.append("Schlafplatz von " + ", ".join(schlaefer))
		if o.get("vorrat") is Dictionary and not (o["vorrat"] as Dictionary).is_empty():
			zeilen.append("Vorrat: " + _habe_text(o["vorrat"]))
		_text(_ges_box, "\n".join(zeilen), 12, B.LEISE)


## Bewohner im Kreis (nach id), Position im Netz-Control
func _netz_orte(netz: Control) -> Dictionary:
	var leute_g: Array = (_ges_daten.get("bewohner", []) as Array).duplicate()
	leute_g.sort_custom(func(a, b): return int(a["id"]) < int(b["id"]))
	var mitte := Vector2(netz.size.x / 2.0, 135.0)
	var r := 100.0
	var orte := {}
	for i in leute_g.size():
		var winkel := TAU * i / leute_g.size() - PI / 2.0
		orte[int(leute_g[i]["id"])] = mitte + Vector2(cos(winkel), sin(winkel)) * r
	return orte


func _netz_zeichnen(netz: Control) -> void:
	var orte := _netz_orte(netz)
	var paare := {}
	for k in _ges_daten.get("netz", []):
		var a := mini(int(k["von"]), int(k["zu"]))
		var b := maxi(int(k["von"]), int(k["zu"]))
		var schluessel := Vector2i(a, b)
		paare[schluessel] = float(paare.get(schluessel, 0.0)) + float(k.get("zuneigung", 0.0))
	for p in paare:
		var wert: float = paare[p] / 2.0  # fehlende Seite zählt als neutral
		if absf(wert) < 0.1 or not orte.has(p.x) or not orte.has(p.y):
			continue
		var farbe := GUT if wert > 0.0 else SCHLECHT
		farbe.a = minf(1.0, 0.25 + absf(wert))
		netz.draw_line(orte[p.x], orte[p.y], farbe, 1.0 + 2.5 * absf(wert), true)
	var schrift := netz.get_theme_default_font()
	var mitte_x := netz.size.x / 2.0
	for b in _ges_daten.get("bewohner", []):
		var id := int(b["id"])
		var pos: Vector2 = orte[id]
		netz.draw_circle(pos, 6.0, _farbe(id))
		if id == _auswahl:
			netz.draw_arc(pos, 9.0, 0.0, TAU, 20, B.GOLD, 2.0)
		var name := String(b.get("name", ""))
		var breite := schrift.get_string_size(name, HORIZONTAL_ALIGNMENT_LEFT, -1, 12).x
		var x := pos.x + 9.0 if pos.x > mitte_x + 1.0 else (pos.x - 9.0 - breite if pos.x < mitte_x - 1.0 else pos.x - breite / 2.0)
		var y := pos.y + (16.0 if pos.y > 135.0 else -9.0)
		netz.draw_string(schrift, Vector2(x, y), name, HORIZONTAL_ALIGNMENT_LEFT, -1, 12, B.HELL)


func _netz_klick(ev: InputEvent, netz: Control) -> void:
	if not (ev is InputEventMouseButton and ev.pressed and ev.button_index == MOUSE_BUTTON_LEFT):
		return
	var orte := _netz_orte(netz)
	for id in orte:
		if (orte[id] as Vector2).distance_to(ev.position) < 12.0:
			netz.accept_event()
			waehlen.emit(id, true)
			return


# --- KI --------------------------------------------------------------------------------------

func _ki_bauen(spalte: Control) -> void:
	var s := _seite(spalte, "ki")
	var r: ScrollContainer = _rollen["ki"]
	s.add_child(r)
	var v := _innen(r)
	var form := GridContainer.new()
	form.columns = 3
	form.add_theme_constant_override("h_separation", 6)
	form.tooltip_text = "Gilt sofort und bleibt nach einem Neustart"
	v.add_child(form)
	_budget_gesamt = _budget_feld(form, "Budget gesamt", "")
	_budget_monat = _budget_feld(form, "je Monat", "kein Limit")
	var k := B.knopf(v, "Budget übernehmen", "Gilt sofort und bleibt nach einem Neustart", _budget_senden, 14)
	k.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	_budget_fehler = _text(v, "", 13, SCHLECHT)
	_budget_fehler.visible = false
	_ki_box = VBoxContainer.new()
	_ki_box.add_theme_constant_override("separation", 3)
	v.add_child(_ki_box)


func _budget_feld(form: GridContainer, name: String, platzhalter: String) -> LineEdit:
	var l := B.label(name, 14, B.LEISE)
	l.autowrap_mode = TextServer.AUTOWRAP_OFF
	l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	form.add_child(l)
	var e := LineEdit.new()
	e.placeholder_text = platzhalter
	e.custom_minimum_size.x = 110
	e.add_theme_font_size_override("font_size", 14)
	e.text_submitted.connect(func(_t): _budget_senden())
	form.add_child(e)
	var d := B.label("$", 14, B.LEISE)
	d.autowrap_mode = TextServer.AUTOWRAP_OFF
	form.add_child(d)
	return e


func _budget_senden() -> void:
	var werte := []
	for e in [_budget_gesamt, _budget_monat]:
		var t := (e as LineEdit).text.strip_edges().replace(",", ".")
		if t != "" and (not t.is_valid_float() or float(t) < 0.0):
			_budget_fehler.text = "Bitte Beträge ab 0 eingeben (leer = kein Monatslimit)."
			_budget_fehler.visible = true
			return
		werte.append(0.0 if t == "" else float(t))
	var a: Dictionary = await bedienung.senden("/api/ki/budget", {"budget_usd": werte[0], "budget_monat_usd": werte[1]})
	_budget_fehler.visible = a["code"] != 200 and a["code"] != 401
	if a["code"] == 200:
		for e in [_budget_gesamt, _budget_monat]:
			e.release_focus()
		bedienung.melden("Budget übernommen: %s gesamt, %s." % [_dollar(werte[0]),
			("%s je Monat" % _dollar(werte[1])) if werte[1] > 0.0 else "ohne Monatslimit"])
		_ki_zeit = -100.0
	elif _budget_fehler.visible:
		_budget_fehler.text = bedienung.fehlertext(a, "Budget nicht möglich.")


func _ki_laden() -> void:
	if _ki_laeuft or bedienung == null:
		return
	_ki_laeuft = true
	_ki_zeit = Time.get_ticks_msec() / 1000.0
	var a: Dictionary = await bedienung.anfrage("/api/ki", HTTPClient.METHOD_GET)
	_ki_laeuft = false
	var k = a["daten"]
	if not (k is Dictionary) or a["code"] != 200:
		return
	var gesamt: Dictionary = k.get("gesamt", {})
	var ausgegeben := float(k.get("ausgegeben", 0.0))
	# Reiterknopf: Kosten auf einen Blick, sobald KI läuft oder schon Geld ausgegeben wurde
	var zeigen: bool = k.get("aktiv", false) or int(gesamt.get("anfragen", 0)) > 0
	_knoepfe["ki"].text = ("KI · %s $" % _komma(ausgegeben, 2)) if ausgegeben >= 0.005 else "KI"
	_knoepfe["ki"].tooltip_text = ("%s ausgegeben" % _dollar(ausgegeben)) if zeigen else "Kosten der Sprachmodelle"
	if _zu or _reiter != "ki":
		return
	# Eingabefelder nur nachführen, solange niemand darin tippt
	if not (_budget_gesamt.has_focus() or _budget_monat.has_focus()):
		_budget_gesamt.text = _komma(float(k.get("budget", 0.0)), 2).trim_suffix(",00")
		_budget_monat.text = _komma(float(k["budget_monat"]), 2).trim_suffix(",00") if k.get("budget_monat") != null else ""
	_leeren(_ki_box)
	_titel(_ki_box, "Budget")
	var budget := float(k.get("budget", 0.0))
	var anteil := minf(1.0, ausgegeben / budget) if budget > 0.0 else 0.0
	_budget_balken("%s von %s" % [_dollar(ausgegeben), _dollar(budget)], anteil, "noch " + _dollar(float(k.get("verbleibend", 0.0))))
	if float(k.get("verbleibend", 0.0)) <= 0.0:
		_text(_ki_box, "Budget erschöpft – die Bewohner denken wieder nach Regeln.", 13, SCHLECHT)
	if k.get("budget_monat") != null and float(k["budget_monat"]) > 0.0:
		var bm := float(k["budget_monat"])
		var am := float(k.get("ausgegeben_monat", 0.0))
		var m := minf(1.0, am / bm)
		_budget_balken("Monat %s: %s von %s" % [String(k.get("monat", "")), _dollar(am), _dollar(bm)], m, "noch " + _dollar(maxf(0.0, bm - am)))
		if m >= 1.0:
			_text(_ki_box, "Monatslimit erreicht – bis zum Monatswechsel denken die Bewohner nach Regeln.", 13, SCHLECHT)
	_titel(_ki_box, "Kosten")
	var je_tag := float(k.get("je_simtag", 0.0))
	_zeile(_ki_box, "je Simulationstag", _dollar(je_tag), "Schnitt der letzten %s Tage" % _komma(float(k.get("tage", 0.0))))
	_zeile(_ki_box, "je Simulationsjahr", "≈ " + _dollar(je_tag * 360.0), "Hochrechnung: 360 Tage")
	var tempo_text: String = bedienung.tempo_text(_tempo) if bedienung.has_method("tempo_text") else ""
	_zeile(_ki_box, "je echter Stunde", ("≈ " + _dollar(float(k["je_echte_stunde"]))) if k.get("je_echte_stunde") != null else "– (pausiert/maximal)",
		"beim Tempo " + tempo_text)
	var letzte: Dictionary = k.get("letzte_echte_stunde", {})
	_zeile(_ki_box, "letzte echte Stunde", "%s · %d Anfragen" % [_dollar(float(letzte.get("kosten", 0.0))), int(letzte.get("anfragen", 0))], "gemessen")
	_titel(_ki_box, "Anfragen")
	var fehl := int(gesamt.get("fehlgeschlagen", 0))
	_zeile(_ki_box, "insgesamt", Diagramm.zahl(float(gesamt.get("anfragen", 0))) + ((" (%d fehlgeschlagen)" % fehl) if fehl > 0 else ""))
	var zwecke: Dictionary = k.get("zwecke", {})
	for z in zwecke:
		_zeile(_ki_box, ZWECK.get(z, z), "%s · %s" % [Diagramm.zahl(float(zwecke[z].get("anfragen", 0))), _dollar(float(zwecke[z].get("kosten", 0.0)))])
	_titel(_ki_box, "Modelle")
	var standard := String(k.get("standard", ""))
	_zeile(_ki_box, "Standard", "feste Regeln" if standard == KEINE_KI else standard)
	var modelle: Dictionary = k.get("modelle", {})
	var namen: Dictionary = k.get("modell_bewohner", {})
	for m in modelle:
		_zeile(_ki_box, "feste Regeln" if m == KEINE_KI else String(m), "%d Bewohner" % int(modelle[m]))
		var wer: Array = namen.get(m, [])
		if not wer.is_empty():
			_text(_ki_box, ", ".join(PackedStringArray(wer)), 12, B.LEISE)
	_text(_ki_box, "Das Modell eines Bewohners lässt sich in seinem Profil ändern.", 12, B.LEISE)


func _budget_balken(text: String, anteil: float, rest: String) -> void:
	_zeile(_ki_box, text, rest)
	var p := B.balken(INNEN, 10)
	p.max_value = 1.0
	p.step = 0.0
	p.value = anteil
	B.balken_faerben(p, 0.0, SCHLECHT if anteil > 0.9 else (Color(0.9, 0.7, 0.25) if anteil > 0.6 else B.GOLD))
	_ki_box.add_child(p)
