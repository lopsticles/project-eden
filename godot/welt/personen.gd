extends CanvasLayer
## Links: die Bewohnerliste (sortierbar; ein Klick wählt aus und fährt die Kamera hin) und das
## Profil des Ausgewählten. Das Profil ist kurz wie im Zielbild; „Mehr“ zeigt alles, was auch die
## 2D-Ansicht zeigt: Denken, Meinungen über andere, Familie, Fertigkeiten, Persönlichkeit,
## Sprachmodell (änderbar wie dort: POST /api/bewohner/{id}/modell) und die eigenen Ereignisse.
## Laufende Werte kommen aus dem Takt, feste aus GET /api/bewohner/{id} (welt.gd holt alle 3 s).

signal waehlen(id: int, zentrieren: bool)  # -1 = Auswahl aufheben
signal profil_veraltet  # nach einer Modelländerung gleich neu holen

const B := preload("res://welt/bausteine.gd")
const TAETIGKEIT := {
	"frei": "hat frei", "unterwegs": "unterwegs", "trinken": "trinkt", "essen": "isst",
	"schlafen": "schläft", "ruhen": "ruht (krank)", "säen": "sät", "ernten": "erntet",
	"holzen": "holzt", "sammeln": "sammelt", "steine": "bricht Steine", "tot": "–",
	"reden": "redet", "besuchen": "geht zu einer Verabredung", "verweilen": "verweilt",
	"umherstreifen": "streift umher", "tauschen": "wartet auf Antwort (Tausch)",
	"versammlung": "auf der Versammlung", "bauen": "baut", "einbrechen": "bricht ein",
	"werkzeug": "stellt Werkzeug her", "spielen": "spielt",
	"ohne_material": "Werkstatt: kein Material", "ausgesperrt": "Werkstatt: kein Zutritt",
}
const ARBEIT := {
	"säen": "säen", "ernten": "ernten", "holzen": "Holz schlagen", "sammeln": "sammeln",
	"steine": "Steine brechen", "keine": "nicht arbeiten", "gehen": "zu einem Ort gehen",
	"aufsuchen": "jemanden aufsuchen", "umherstreifen": "umherstreifen", "ausruhen": "ausruhen",
	"nichts": "frei sein", "bauen": "bauen", "werkzeug": "Werkzeug herstellen",
}
const WARE := {"nahrung": "Nahrung", "holz": "Holz", "stein": "Stein", "werkzeug": "Werkzeug"}
const BEDARF := [["saettigung", "Sättigung"], ["durst", "Durst"], ["energie", "Energie"], ["gesundheit", "Gesundheit"]]
const ZUEGE := [["offenheit", "Offenheit"], ["vertraeglichkeit", "Verträglichkeit"], ["fleiss", "Fleiß"], ["risikofreude", "Risikofreude"]]
const SORTIERUNG := [["name", "Name"], ["alter", "Alter"], ["gesundheit", "Gesundheit"], ["taetigkeit", "Tätigkeit"]]
const KEINE_KI := "regeln"
const BREITE := 340.0
const ABLAGE := "user://bedienung.cfg"

var orte := {}  # Ort-id → {"name", "gebaeude"?} aus gelaende.gd
var leute := {}  # Bewohner-id → letzter Datensatz aus dem Takt (bewohner.gd)
var details := {}  # GET /api/bewohner/{id} des Ausgewählten, leer = noch nicht da
var bedienung: Node  # HTTP mit Zugangsschlüssel und Meldungen (bedienung.gd)

var _auswahl := -1
var _liste_offen := false
var _mehr := false
var _sortierung := "name"
var _naechste_liste := 0.0

var _liste: PanelContainer
var _liste_zahl: Label
var _liste_rollen: ScrollContainer
var _zeilen_box: VBoxContainer
var _zeilen: Array[Dictionary] = []

var _profil: PanelContainer
var _profil_rollen: ScrollContainer
var _name: Label
var _text: Label
var _vorhaben: Label
var _habe: Label
var _familie_kurz: Label
var _koennen: Label
var _balken := {}
var _mehr_knopf: Button
var _mehr_box: VBoxContainer
var _denken_box: VBoxContainer
var _denken_zeichen := ""
var _krankheit: Label
var _modell: Label
var _kosten: Label
var _modell_form: HBoxContainer
var _modell_eingabe: LineEdit
var _modell_vorschlaege: MenuButton
var _modell_fehler: Label
var _vorschlaege := 0  # 0 = noch nicht geholt, 1 = läuft, 2 = da
var _ereignis_box: VBoxContainer
var _ereignis_zeichen := ""
var _gesehen := {}  # die zuletzt eingearbeiteten `details` (dasselbe Objekt = nichts zu tun)


func _ready() -> void:
	var ablage := ConfigFile.new()
	if ablage.load(ABLAGE) == OK:
		_mehr = bool(ablage.get_value("profil", "mehr", false))
		_liste_offen = bool(ablage.get_value("profil", "liste", false))
		_sortierung = String(ablage.get_value("profil", "sortierung", "name"))
	var wurzel := Control.new()
	wurzel.set_anchors_preset(Control.PRESET_FULL_RECT)
	wurzel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(wurzel)
	_liste_bauen(wurzel)
	_profil_bauen(wurzel)
	_liste.visible = _liste_offen


func _merken(schluessel: String, wert) -> void:
	var ablage := ConfigFile.new()
	ablage.load(ABLAGE)
	ablage.set_value("profil", schluessel, wert)
	ablage.save(ABLAGE)


## Platz für die linke Spalte: unter der Kopfleiste bis über Status- und Steuerleiste.
func _hoehe_frei() -> float:
	return maxf(160.0, get_viewport().get_visible_rect().size.y - 70.0 - 110.0)


func _process(_delta: float) -> void:
	# Rollbereiche so hoch wie ihr Inhalt, höchstens bis zur Steuerleiste
	for r in [_liste_rollen, _profil_rollen]:
		if r.get_parent().get_parent().visible:
			var inhalt: Control = r.get_child(0)
			var h := minf(inhalt.get_combined_minimum_size().y, _hoehe_frei() - 60.0)
			if not is_equal_approx(r.custom_minimum_size.y, h):
				r.custom_minimum_size.y = h
	var jetzt := Time.get_ticks_msec() / 1000.0
	if _liste.visible and jetzt >= _naechste_liste:
		_naechste_liste = jetzt + 0.5
		_liste_fuellen()


func _unhandled_key_input(event: InputEvent) -> void:
	if not (event is InputEventKey and event.pressed and not event.echo):
		return
	if event.keycode == KEY_ESCAPE:
		if _auswahl >= 0:
			waehlen.emit(-1, false)
		elif _liste.visible:
			liste_umschalten()
		else:
			return
		get_viewport().set_input_as_handled()
	elif event.keycode == KEY_TAB:
		liste_umschalten()
		get_viewport().set_input_as_handled()


# --- Liste -----------------------------------------------------------------------------------

func _liste_bauen(wurzel: Control) -> void:
	_liste = B.tafel(wurzel, 12)
	_liste.position = Vector2(14, 70)
	_liste.custom_minimum_size.x = BREITE
	var s := VBoxContainer.new()
	s.add_theme_constant_override("separation", 6)
	_liste.add_child(s)
	var kopf := HBoxContainer.new()
	s.add_child(kopf)
	var titel := B.label("Bewohner", 20, B.GOLD)
	titel.autowrap_mode = TextServer.AUTOWRAP_OFF
	kopf.add_child(titel)
	_liste_zahl = B.label("", 16, B.LEISE)
	_liste_zahl.autowrap_mode = TextServer.AUTOWRAP_OFF
	_liste_zahl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_liste_zahl.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	kopf.add_child(_liste_zahl)
	var sort := OptionButton.new()
	sort.focus_mode = Control.FOCUS_NONE
	sort.tooltip_text = "Sortieren"
	sort.add_theme_font_size_override("font_size", 14)
	for i in SORTIERUNG.size():
		sort.add_item(SORTIERUNG[i][1], i)
		if SORTIERUNG[i][0] == _sortierung:
			sort.select(i)
	sort.item_selected.connect(func(i):
		_sortierung = SORTIERUNG[i][0]
		_merken("sortierung", _sortierung)
		_liste_fuellen())
	kopf.add_child(sort)
	B.knopf(kopf, "×", "Liste schließen (Tab)", liste_umschalten)
	_liste_rollen = ScrollContainer.new()
	_liste_rollen.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	s.add_child(_liste_rollen)
	_zeilen_box = VBoxContainer.new()
	_zeilen_box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_zeilen_box.add_theme_constant_override("separation", 2)
	_liste_rollen.add_child(_zeilen_box)


func liste_umschalten() -> void:
	_liste_offen = not _liste_offen
	_merken("liste", _liste_offen)
	_sichtbarkeit()
	if _liste.visible:
		_liste_fuellen()


func _sichtbarkeit() -> void:
	_profil.visible = _auswahl >= 0 and leute.has(_auswahl)
	_liste.visible = _liste_offen and not _profil.visible


func _sortiert() -> Array:
	var liste: Array = leute.values()
	var schluessel := _sortierung
	liste.sort_custom(func(a, b):
		var la: bool = a.get("lebendig", true)
		var lb: bool = b.get("lebendig", true)
		if la != lb:
			return la
		match schluessel:
			"alter":
				return int(a.get("alter", 0)) > int(b.get("alter", 0))
			"gesundheit":
				return float(a.get("beduerfnisse", {}).get("gesundheit", 0)) < float(b.get("beduerfnisse", {}).get("gesundheit", 0))
			"taetigkeit":
				return String(a.get("taetigkeit", "")) < String(b.get("taetigkeit", ""))
		return String(a.get("name", "")).naturalnocasecmp_to(String(b.get("name", ""))) < 0)
	return liste


## Zeilen werden weiterverwendet (nur Texte und Werte neu): So geht kein Klick verloren, wenn
## mitten darin ein Takt kommt.
func _liste_fuellen() -> void:
	var liste := _sortiert()
	var lebend := 0
	for b in liste:
		if b.get("lebendig", true):
			lebend += 1
	_liste_zahl.text = " (%d)" % lebend
	while _zeilen.size() < liste.size():
		_zeilen.append(_zeile_anlegen())
	for i in _zeilen.size():
		var z: Dictionary = _zeilen[i]
		z["knopf"].visible = i < liste.size()
		if i >= liste.size():
			continue
		var b: Dictionary = liste[i]
		var lebt: bool = b.get("lebendig", true)
		z["knopf"].set_meta("id", int(b.get("id", -1)))
		z["name"].text = String(b.get("name", "?")) + ("" if lebt else " †")
		z["name"].add_theme_color_override("font_color", B.HELL if lebt else B.LEISE)
		var t := String(b.get("taetigkeit", "frei"))
		z["unter"].text = "%d J. · %s" % [int(b.get("alter", 0)), TAETIGKEIT.get(t, t) if lebt else String(b.get("zustand", ""))]
		var g := float(b.get("beduerfnisse", {}).get("gesundheit", 0.0))
		z["balken"].visible = lebt
		z["balken"].value = g
		z["balken"].tooltip_text = "Gesundheit %d" % roundi(g)
		B.balken_faerben(z["balken"], g)


func _zeile_anlegen() -> Dictionary:
	var k := Button.new()
	k.focus_mode = Control.FOCUS_NONE
	k.custom_minimum_size = Vector2(0, 42)
	var leer := StyleBoxEmpty.new()
	var drueber := StyleBoxFlat.new()
	drueber.bg_color = Color(0.42, 0.3, 0.17, 0.6)
	drueber.set_corner_radius_all(5)
	k.add_theme_stylebox_override("normal", leer)
	k.add_theme_stylebox_override("hover", drueber)
	k.add_theme_stylebox_override("pressed", drueber)
	k.pressed.connect(func(): waehlen.emit(int(k.get_meta("id", -1)), true))
	var reihe := HBoxContainer.new()
	reihe.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	reihe.offset_left = 6
	reihe.offset_right = -6
	reihe.mouse_filter = Control.MOUSE_FILTER_IGNORE
	k.add_child(reihe)
	var spalte := VBoxContainer.new()
	spalte.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	spalte.alignment = BoxContainer.ALIGNMENT_CENTER
	spalte.add_theme_constant_override("separation", -2)
	spalte.mouse_filter = Control.MOUSE_FILTER_IGNORE
	reihe.add_child(spalte)
	var name := B.label("", 16, B.HELL)
	name.autowrap_mode = TextServer.AUTOWRAP_OFF
	spalte.add_child(name)
	var unter := B.label("", 13, B.LEISE)
	unter.autowrap_mode = TextServer.AUTOWRAP_OFF
	unter.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	spalte.add_child(unter)
	var balken := B.balken(64, 8)
	reihe.add_child(balken)
	_zeilen_box.add_child(k)
	return {"knopf": k, "name": name, "unter": unter, "balken": balken}


# --- Profil ----------------------------------------------------------------------------------

func _profil_bauen(wurzel: Control) -> void:
	_profil = B.tafel(wurzel, 14)
	_profil.position = Vector2(14, 70)
	_profil.custom_minimum_size.x = BREITE
	_profil.visible = false
	var aussen := VBoxContainer.new()
	aussen.add_theme_constant_override("separation", 6)
	_profil.add_child(aussen)
	var kopf := HBoxContainer.new()
	aussen.add_child(kopf)
	_name = B.label("", 22, B.GOLD)
	_name.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	kopf.add_child(_name)
	B.knopf(kopf, "☰", "Bewohnerliste (Tab)", func():
		if not _liste_offen:
			liste_umschalten()
		waehlen.emit(-1, false))
	B.knopf(kopf, "×", "Schließen (Esc)", func(): waehlen.emit(-1, false))
	_profil_rollen = ScrollContainer.new()
	_profil_rollen.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	aussen.add_child(_profil_rollen)
	var p := VBoxContainer.new()
	p.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	p.add_theme_constant_override("separation", 6)
	_profil_rollen.add_child(p)
	_text = _breit(p, B.label("", 16, B.HELL))
	_vorhaben = _breit(p, B.label("", 15, Color(0.92, 0.86, 0.7)))
	_habe = _breit(p, B.label("", 15, B.HELL))
	_familie_kurz = _breit(p, B.label("", 15, Color(1.0, 0.82, 0.86)))
	_koennen = _breit(p, B.label("", 15, B.HELL))
	for b in BEDARF:
		_balken[b[0]] = _balken_zeile(p, b[1], 0.0, 100.0, "")
	_mehr_knopf = B.knopf(p, "", "Alles über diesen Bewohner", _mehr_umschalten, 15)
	_mehr_box = VBoxContainer.new()
	_mehr_box.add_theme_constant_override("separation", 6)
	p.add_child(_mehr_box)
	_denken_box = VBoxContainer.new()
	_denken_box.add_theme_constant_override("separation", 5)
	_mehr_box.add_child(_denken_box)
	_krankheit = _breit(_mehr_box, B.label("", 15, B.HELL))
	# Sprachmodell
	_mehr_box.add_child(B.label("Sprachmodell", 17, B.GOLD))
	_modell = _breit(_mehr_box, B.label("", 15, B.HELL))
	_kosten = _breit(_mehr_box, B.label("", 14, B.LEISE))
	_modell_form = HBoxContainer.new()
	_modell_form.add_theme_constant_override("separation", 4)
	_mehr_box.add_child(_modell_form)
	_modell_eingabe = LineEdit.new()
	_modell_eingabe.placeholder_text = "Standardmodell"
	_modell_eingabe.tooltip_text = "Modell für diesen Bewohner – leer = Standardmodell der Welt, „regeln“ = ohne KI"
	_modell_eingabe.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_modell_eingabe.add_theme_font_size_override("font_size", 14)
	_modell_eingabe.text_submitted.connect(func(_t): _modell_senden())
	_modell_form.add_child(_modell_eingabe)
	_modell_vorschlaege = MenuButton.new()
	_modell_vorschlaege.text = "▾"
	_modell_vorschlaege.tooltip_text = "Vorschläge"
	_modell_vorschlaege.focus_mode = Control.FOCUS_NONE
	_modell_vorschlaege.get_popup().index_pressed.connect(func(i):
		_modell_eingabe.text = _modell_vorschlaege.get_popup().get_item_text(i)
		_modell_eingabe.grab_focus())

	_modell_form.add_child(_modell_vorschlaege)
	B.knopf(_modell_form, "Übernehmen", "Gilt ab der nächsten Anfrage", _modell_senden, 14)
	_modell_fehler = _breit(_mehr_box, B.label("", 14, Color(1.0, 0.55, 0.45)))
	_modell_fehler.visible = false
	# eigene Ereignisse
	_mehr_box.add_child(B.label("Ereignisse", 17, B.GOLD))
	_ereignis_box = VBoxContainer.new()
	_ereignis_box.add_theme_constant_override("separation", 4)
	_mehr_box.add_child(_ereignis_box)
	_mehr_zeigen()


func _breit(eltern: Control, l: Label) -> Label:
	l.custom_minimum_size.x = BREITE - 40.0
	eltern.add_child(l)
	return l


## Name, Balken, Wert: gibt den Balken zurück.
func _balken_zeile(eltern: Control, name: String, wert: float, hoechst: float, text: String, farbe := Color(0, 0, 0, 0)) -> ProgressBar:
	var zeile := HBoxContainer.new()
	var n := B.label(name, 15, B.HELL)
	n.autowrap_mode = TextServer.AUTOWRAP_OFF
	n.custom_minimum_size.x = 118
	zeile.add_child(n)
	var p := B.balken(130 if text != "" else 180, 14)
	p.max_value = hoechst
	p.step = 0.0
	p.value = wert
	B.balken_faerben(p, wert / hoechst * 100.0, farbe)
	zeile.add_child(p)
	if text != "":
		var w := B.label(text, 14, B.LEISE)
		w.autowrap_mode = TextServer.AUTOWRAP_OFF
		w.custom_minimum_size.x = 44
		w.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		zeile.add_child(w)
	eltern.add_child(zeile)
	return p


func _mehr_umschalten() -> void:
	_mehr = not _mehr
	_merken("mehr", _mehr)
	_mehr_zeigen()


func _mehr_zeigen() -> void:
	_mehr_knopf.text = "Weniger ▴" if _mehr else "Mehr ▾"
	_mehr_box.visible = _mehr
	_gesehen = {}
	_profil_rollen.scroll_vertical = 0


## Jedes Bild aus welt.gd. `gesagt`: laufende Rede oder letzter Wortwechsel (sprechblasen.gd)
func profil_zeigen(id: int, gesagt := "") -> void:
	if id != _auswahl:
		_auswahl = id
		_denken_zeichen = ""
		_ereignis_zeichen = ""
		_gesehen = {}
		_modell_fehler.visible = false
		_modell_eingabe.text = ""
		_modell_eingabe.release_focus()
		_profil_rollen.scroll_vertical = 0
	_sichtbarkeit()
	if not _profil.visible:
		return
	var b: Dictionary = leute[id]
	var lebt: bool = b.get("lebendig", true)
	var alter := int(b.get("alter", 0))
	var stufe := " (Kleinkind)" if alter < 6 else (" (Kind)" if alter < 14 else "")
	_name.text = "%s, %d%s%s" % [b.get("name", "?"), alter, stufe, "" if lebt else " †"]
	var t := String(b.get("taetigkeit", "frei"))
	_text.text = "%s · %s" % [TAETIGKEIT.get(t, t), b.get("zustand", "")] if lebt else String(b.get("zustand", ""))
	# An Gebäuden steht dabei, an welchem (bauen, einbrechen, Werkstatt, drinnen schlafen)
	var ziel = b.get("ziel")
	if ziel != null and orte.get(int(ziel), {}).get("gebaeude", false) and t != "unterwegs":
		_text.text += "\n" + ("in " if t in ["schlafen", "ruhen", "werkzeug"] else "an ") + String(orte[int(ziel)]["name"])
	elif ziel != null and t == "unterwegs" and orte.has(int(ziel)):
		_text.text += " → " + String(orte[int(ziel)]["name"])
	# KI-Bewohner: freies Vorhaben und Gedanke (leer ohne KI)
	var zeilen: Array[String] = []
	var vorhaben := _text_von(b.get("vorhaben"))
	var gedanke := _text_von(b.get("gedanke"))
	if vorhaben != "":
		zeilen.append("Vorhaben: " + vorhaben)
	if gedanke != "" and gedanke != vorhaben:
		zeilen.append("„%s“" % gedanke)
	if gesagt != "":
		zeilen.append("Gespräch: " + gesagt)
	_vorhaben.text = "\n".join(zeilen)
	_vorhaben.visible = not zeilen.is_empty()
	var habe = b.get("habe", {})
	var teile: Array[String] = []
	if typeof(habe) == TYPE_DICTIONARY:
		for k in habe:
			if float(habe[k]) > 0.05:
				teile.append("%s %s" % [B.zahl(float(habe[k])), WARE.get(k, k)])
	_habe.text = "Habe: " + (" · ".join(teile) if not teile.is_empty() else "nichts")
	var bett = b.get("schlafplatz")
	_habe.text += "\nSchläft: " + (String(orte[int(bett)]["name"]) if bett != null and orte.has(int(bett)) else "am Lagerfeuer")
	_habe.visible = b.has("habe")
	var eigene: Dictionary = details if int(details.get("id", -1)) == id else {}
	_familie_kurz_zeigen(b, eigene.get("familie", {}) if typeof(eigene.get("familie")) == TYPE_DICTIONARY else {})
	_koennen_zeigen(eigene)
	var bed: Dictionary = b.get("beduerfnisse", {})
	for k in _balken:
		_balken[k].get_parent().visible = lebt
		var wert := float(bed.get(k, 0.0))
		_balken[k].value = wert
		B.balken_faerben(_balken[k], wert)
	if _mehr:
		_mehr_fuellen(b, eigene)


static func _text_von(x) -> String:
	return "" if x == null else String(x)


## Partner, Kinder, Eltern, Schwangerschaft – aus dem Profil, sonst (ältere Server, Profil noch
## nicht geladen) aus `partner`/`eltern`/`schwanger` im Takt mit den Namen aus dem Takt.
## Bei „Mehr“ stehen sie anklickbar weiter unten.
func _familie_kurz_zeigen(b: Dictionary, f: Dictionary) -> void:
	var zeilen: Array[String] = []
	var partner := _personen(f.get("partner"), b.get("partner", []))
	if partner != "":
		zeilen.append("♥ " + partner)
	var kinder := _personen(f.get("kinder"), [], true)
	if kinder != "":
		zeilen.append("Kinder: " + kinder)
	var eltern := _personen(f.get("eltern"), b.get("eltern", []))
	if eltern != "":
		zeilen.append("Eltern: " + eltern)
	if f.get("schwanger") != null and String(f["schwanger"]) != "":
		zeilen.append("schwanger " + String(f["schwanger"]))
	elif b.get("schwanger", false):
		zeilen.append("schwanger")
	_familie_kurz.text = "\n".join(zeilen)
	_familie_kurz.visible = not zeilen.is_empty() and not (_mehr and not f.is_empty())


func _personen(aus_profil, ids, mit_alter := false) -> String:
	var namen: Array[String] = []
	if typeof(aus_profil) == TYPE_ARRAY:
		for p in aus_profil:
			var n := String(p.get("name", "?"))
			if mit_alter:
				n += " (%d)" % int(p.get("alter", 0))
			if not p.get("lebendig", true):
				n += " †"
			namen.append(n)
	elif typeof(ids) == TYPE_ARRAY:
		for i in ids:
			if i != null:
				namen.append(String(leute.get(int(i), {}).get("name", "#%d" % int(i))))
	return ", ".join(namen)


## Die drei besten Fertigkeiten (0–1 → Prozent), nur aus dem Profil; bei „Mehr“ alle als Balken.
func _koennen_zeigen(d: Dictionary) -> void:
	var werte = d.get("fertigkeiten", {})
	var namen = d.get("fertigkeit_namen", {})
	if _mehr or typeof(werte) != TYPE_DICTIONARY or werte.is_empty():
		_koennen.visible = false
		return
	var liste: Array = werte.keys()
	liste.sort_custom(func(a, b): return float(werte[a]) > float(werte[b]))
	if float(werte[liste[0]]) < 0.005:
		_koennen.text = "Kann: noch nichts gelernt"
		_koennen.visible = true
		return
	var teile: Array[String] = []
	for k in liste.slice(0, 3):
		var name := String(namen.get(k, k)) if typeof(namen) == TYPE_DICTIONARY else String(k)
		teile.append("%s %d %%" % [name, roundi(float(werte[k]) * 100.0)])
	_koennen.text = "Kann: " + " · ".join(teile)
	_koennen.visible = true


# --- Mehr ------------------------------------------------------------------------------------

func _mehr_fuellen(b: Dictionary, d: Dictionary) -> void:
	var lebt: bool = b.get("lebendig", true)
	var krank := float(b.get("krankheit", d.get("krankheit", 0.0)))
	_krankheit.text = "Krankheit: " + ("–" if not lebt else ("Schwere %d" % roundi(krank) if krank > 0.0 else "keine"))
	if d.is_empty():
		_modell.text = "…"
		_kosten.text = ""
		_modell_form.visible = false
		return
	if is_same(d, _gesehen):
		return
	_gesehen = d
	# Teile, die sich selten ändern, nur neu bauen, wenn sich ihr Inhalt geändert hat
	var zeichen := JSON.stringify([d.get("plan"), d.get("ziel_text"), d.get("rueckblicke", []).slice(0, 1),
		d.get("beziehungen"), d.get("familie"), d.get("fertigkeiten"), d.get("persoenlichkeit"),
		d.get("konstitution"), d.get("geboren"), d.get("todeszeit")])
	if zeichen != _denken_zeichen:
		_denken_zeichen = zeichen
		_denken_bauen(d)
	var ki = d.get("ki", {})
	if typeof(ki) == TYPE_DICTIONARY:
		var wirksam := String(ki.get("wirksam", ""))
		_modell.text = "Denkt mit: %s%s" % ["feste Regeln" if wirksam == KEINE_KI else wirksam,
			" (eigens zugewiesen)" if ki.get("modell") != null else " (Standard der Welt)"]
		var anfragen := int(ki.get("anfragen", 0))
		_kosten.text = "Bisher: " + ("%d Anfragen · %s" % [anfragen, _dollar(float(ki.get("kosten", 0.0)))] if anfragen > 0 else "keine Anfragen")
		if not _modell_eingabe.has_focus():
			_modell_eingabe.text = _text_von(ki.get("modell"))
	_modell_form.visible = lebt
	if lebt and _vorschlaege == 0:
		_vorschlaege_laden()
	var ereignisse: Array = d.get("ereignisse", []) if typeof(d.get("ereignisse")) == TYPE_ARRAY else []
	var ez := JSON.stringify(ereignisse.map(func(e): return e.get("id")))
	if ez != _ereignis_zeichen:
		_ereignis_zeichen = ez
		_ereignisse_bauen(ereignisse)


static func _dollar(w: float) -> String:
	return ("%.2f $" if w >= 1.0 else "%.4f $") % w


func _abschnitt(titel: String) -> void:
	_denken_box.add_child(B.label(titel, 17, B.GOLD))


func _angabe(name: String, wert: String) -> void:
	var l := B.label("", 15, B.HELL)
	l.text = "%s: %s" % [name, wert]
	_breit(_denken_box, l)


func _denken_bauen(d: Dictionary) -> void:
	for k in _denken_box.get_children():
		k.queue_free()
	# Denken
	var plan = d.get("plan")
	var hat_denken: bool = plan is Dictionary or _text_von(d.get("ziel_text")) != "" or not d.get("rueckblicke", []).is_empty()
	if hat_denken:
		_abschnitt("Denken")
	if plan is Dictionary and _text_von(plan.get("gedanke")) != "":
		_breit(_denken_box, B.label("„%s“" % _text_von(plan["gedanke"]), 15, Color(0.92, 0.86, 0.7)))
	if _text_von(d.get("ziel_text")) != "":
		_angabe("Ziel", _text_von(d["ziel_text"]))
	if plan is Dictionary:
		var tun := _text_von(plan.get("tun") if plan.get("tun") != null else plan.get("arbeit"))
		var heute: Array[String] = []
		heute.append((String(ARBEIT.get(tun, tun)) + (" (%s)" % plan["wo"] if plan.get("wo") != null else "")) if tun != "" else "arbeitet, wo es nötig ist")
		if plan.get("von") != null and plan.get("bis") != null:
			heute.append("%d–%d Uhr" % [int(plan["von"]), int(plan["bis"])])
		if plan.get("ertrag") == "behalten":
			heute.append("behält, was er erarbeitet")
		if plan.get("austausch") != null:
			heute.append("%s (%s)" % [plan["austausch"], _text_von(plan.get("austausch_stand"))])
		if _text_von(plan.get("abgelehnt")) != "":
			heute.append("(%s)" % plan["abgelehnt"])
		if plan.get("essen") == "sparsam":
			heute.append("isst sparsam")
		if plan.get("treffen") != null:
			heute.append("will %s treffen%s" % [plan["treffen"], " ✓" if plan.get("getroffen", false) else ""])
		_angabe("Heute", " · ".join(heute))
	var rueck: Array = d.get("rueckblicke", [])
	if not rueck.is_empty():
		var r: Dictionary = rueck[0]
		_breit(_denken_box, B.label("Rückblick %s" % _text_von(r.get("zeit")), 13, B.LEISE))
		_breit(_denken_box, B.label(_text_von(r.get("text")), 15, B.HELL))
	# Meinungen über andere
	var bez: Array = d.get("beziehungen", [])
	if not bez.is_empty():
		_abschnitt("Meinungen über andere")
		for r in bez:
			var zeile := HBoxContainer.new()
			var k := B.knopf(zeile, String(r.get("name", "?")), _text_von(r.get("text")), waehlen.emit.bind(int(r.get("id", -1)), true), 15, true)
			k.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			for w in [["♥", "zuneigung", "Zuneigung"], ["⚖", "vertrauen", "Vertrauen"]]:
				var x := float(r.get(w[1], 0.0))
				var l := B.label("%s %s" % [w[0], B.vorzeichen(x)], 14, Color(0.6, 0.85, 0.5) if x >= 0.0 else Color(1.0, 0.55, 0.45))
				l.autowrap_mode = TextServer.AUTOWRAP_OFF
				l.custom_minimum_size.x = 64
				l.tooltip_text = w[2]
				l.mouse_filter = Control.MOUSE_FILTER_PASS
				zeile.add_child(l)
			_denken_box.add_child(zeile)
			if _text_von(r.get("notiz")) != "":
				var n := B.label("   " + String(r["notiz"]), 13, B.LEISE)
				_breit(_denken_box, n)
	# Familie (anklickbar)
	var f = d.get("familie", {})
	if f is Dictionary:
		_abschnitt("Familie")
		var leer := true
		for teil in [["partner", "Partnerschaft"], ["eltern", "Eltern"], ["kinder", "Kinder"]]:
			var liste = f.get(teil[0], [])
			if not (liste is Array) or liste.is_empty():
				continue
			leer = false
			var zeile := HFlowContainer.new()
			zeile.custom_minimum_size.x = BREITE - 40.0
			var n := B.label(teil[1] + ":", 15, B.LEISE)
			n.autowrap_mode = TextServer.AUTOWRAP_OFF
			zeile.add_child(n)
			for p in liste:
				B.knopf(zeile, "%s (%d%s)" % [p.get("name", "?"), int(p.get("alter", 0)), "" if p.get("lebendig", true) else " †"],
					"", waehlen.emit.bind(int(p.get("id", -1)), true), 15, true)
			_denken_box.add_child(zeile)
		if _text_von(f.get("schwanger")) != "":
			leer = false
			_angabe("Schwanger", String(f["schwanger"]))
		if f.get("kinderwunsch") != null:
			leer = false
			_angabe("Kinderwunsch", "ja" if f["kinderwunsch"] else "nein")
		if leer:
			_breit(_denken_box, B.label("keine Familie im Dorf", 15, B.LEISE))
	# Fertigkeiten
	var werte = d.get("fertigkeiten", {})
	var namen = d.get("fertigkeit_namen", {})
	if werte is Dictionary and not werte.is_empty() and namen is Dictionary:
		_abschnitt("Fertigkeiten")
		for k in namen:
			var w := float(werte.get(k, 0.0))
			_balken_zeile(_denken_box, String(namen[k]), w, 1.0, ("%.2f" % w).replace(".", ","), B.GOLD)
	# Persönlichkeit und Körper
	var pers = d.get("persoenlichkeit", {})
	if pers is Dictionary and not pers.is_empty():
		_abschnitt("Persönlichkeit")
		for z in ZUEGE:
			var w := float(pers.get(z[0], 0.0))
			_balken_zeile(_denken_box, z[1], w, 1.0, ("%.2f" % w).replace(".", ","), B.GOLD)
	if d.get("konstitution") != null:
		var k := float(d["konstitution"])
		_angabe("Konstitution", ("%.2f" % k).replace(".", ",") + (" (robust)" if k >= 1.1 else (" (zart)" if k <= 0.9 else "")))
	if _text_von(d.get("geboren")) != "":
		_angabe("Geboren", String(d["geboren"]))
	if d.get("todeszeit") != null:
		_angabe("Gestorben", "%s – %s" % [d["todeszeit"], _text_von(d.get("todesursache"))])


func _ereignisse_bauen(liste: Array) -> void:
	for k in _ereignis_box.get_children():
		k.queue_free()
	if liste.is_empty():
		_breit(_ereignis_box, B.label("Keine Ereignisse.", 14, B.LEISE))
		return
	for i in range(liste.size() - 1, maxi(-1, liste.size() - 16), -1):
		var e: Dictionary = liste[i]
		_breit(_ereignis_box, B.label(_text_von(e.get("zeit")), 12, B.LEISE))
		_breit(_ereignis_box, B.label(_text_von(e.get("text")), 14, B.HELL))


# --- Sprachmodell ----------------------------------------------------------------------------

## Vorschläge wie in der 2D-Ansicht: feste Regeln, Standardmodell, alle benutzten Modelle, „test“.
func _vorschlaege_laden() -> void:
	if bedienung == null:
		return
	_vorschlaege = 1
	var a: Dictionary = await bedienung.anfrage("/api/ki", HTTPClient.METHOD_GET)
	var k = a["daten"]
	if a["code"] != 200 or not (k is Dictionary):
		_vorschlaege = 0
		return
	var menge: Array[String] = [KEINE_KI]
	for m in [k.get("standard")] + (k.get("modelle", {}) as Dictionary).keys() + (["test"] if "test" in k.get("anbieter", []) else []):
		if m != null and String(m) != "" and not String(m) in menge:
			menge.append(String(m))
	var popup := _modell_vorschlaege.get_popup()
	popup.clear()
	for m in menge:
		popup.add_item(m)
	_vorschlaege = 2


func _modell_senden() -> void:
	if _auswahl < 0 or bedienung == null:
		return
	var id := _auswahl
	var text := _modell_eingabe.text.strip_edges()
	var a: Dictionary = await bedienung.senden("/api/bewohner/%d/modell" % id, {"modell": text if text != "" else null})
	if id != _auswahl:
		return
	_modell_fehler.visible = a["code"] != 200 and a["code"] != 401
	if a["code"] == 200:
		_modell_eingabe.release_focus()
		bedienung.melden("Modell übernommen – gilt ab der nächsten Anfrage.")
		profil_veraltet.emit()
		_vorschlaege = 0  # ein neues Modell gehört in die Vorschläge
	elif _modell_fehler.visible:
		_modell_fehler.text = bedienung.fehlertext(a, "Modell nicht möglich.")
