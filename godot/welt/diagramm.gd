extends Control
## Ein Verlaufsdiagramm der Statistik wie in statistik.js: eine y-Achse, Reihen in fester
## Farbfolge, Winter als zartes Band, Eingriffe als Linien, Fadenkreuz über alle Diagramme
## (gemeinsamer Zeitpunkt `zustand.tick`), Tooltip nur im berührten Diagramm.

signal zeigen(tick: int, quelle: Control)  # -1 = nichts

const FARBEN := [Color("#338ced"), Color("#e76624"), Color("#00a888")]
const HELL := Color(0.98, 0.93, 0.82)
const LEISE := Color(0.82, 0.76, 0.64)
const GOLD := Color(0.86, 0.7, 0.42)
const TAG := 24
const TAGE_JAHR := 360
const TAGE_ZEIT := 90
const JAHRESZEITEN := ["Frühling", "Sommer", "Herbst", "Winter"]
const HOEHE := 104.0
const RAND := {"links": 38.0, "rechts": 8.0, "oben": 6.0, "unten": 18.0}

var def := {}  # {"titel", "reihen": [[feld, name], …], "max"?, "ganz"?}
var punkte: Array = []  # gemeinsam mit den anderen Diagrammen
var eingriffe: Array = []
var zustand := {"tick": -1, "quelle": null}  # gemeinsam: Fadenkreuz

var _kopf := 20.0


func einrichten(d: Dictionary, breite: float) -> void:
	def = d
	_kopf = 20.0 + (16.0 if d["reihen"].size() > 1 else 0.0)
	custom_minimum_size = Vector2(breite, _kopf + HOEHE)
	mouse_filter = Control.MOUSE_FILTER_PASS  # Mausrad soll weiter die Liste rollen
	mouse_exited.connect(func(): zeigen.emit(-1, self))


static func zeit_text(tick: int, lang := true) -> String:
	var tag := tick / TAG
	var jahr := tag / TAGE_JAHR + 1
	var im_jahr := tag % TAGE_JAHR + 1
	if not lang:
		return "T%d J%d" % [im_jahr, jahr]
	return "Tag %d · %s · Jahr %d" % [im_jahr, JAHRESZEITEN[(im_jahr - 1) / TAGE_ZEIT], jahr]


static func zahl(v: float) -> String:
	var n := int(roundf(v))
	var s := str(absi(n))
	var aus := ""
	while s.length() > 3:
		aus = "." + s.substr(s.length() - 3) + aus
		s = s.substr(0, s.length() - 3)
	return ("−" if n < 0 else "") + s + aus


## Runde Achsenwerte: 0, 500, 1000 …
static func _schritte(hoechst: float, anzahl: float) -> Array[float]:
	if hoechst <= 0.0:
		return [0.0, 1.0]
	var roh := hoechst / anzahl
	var groesse := pow(10.0, floorf(log(roh) / log(10.0)))
	var schritt := 10.0 * groesse
	for f in [1.0, 2.0, 2.5, 5.0, 10.0]:
		if f * groesse >= roh:
			schritt = f * groesse
			break
	var werte: Array[float] = []
	var v := 0.0
	while v <= hoechst + schritt * 0.001:
		werte.append(v)
		v += schritt
	if werte[-1] < hoechst:
		werte.append(werte[-1] + schritt)
	return werte


func _von() -> int:
	return int(punkte[0]["tick"]) if not punkte.is_empty() else 0


func _bis() -> int:
	return maxi(_von() + TAG, int(punkte[-1]["tick"]) if not punkte.is_empty() else TAG)


func _x(t: float) -> float:
	var b := size.x - RAND["links"] - RAND["rechts"]
	return RAND["links"] + (t - _von()) / float(_bis() - _von()) * b


func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and not punkte.is_empty():
		var bester: Dictionary = punkte[0]
		var abstand := INF
		for p in punkte:
			var a := absf(_x(float(p["tick"])) - event.position.x)
			if a < abstand:
				abstand = a
				bester = p
		zeigen.emit(int(bester["tick"]), self)


func _wert(p: Dictionary, feld: String) -> float:
	return float(p.get(feld, 0.0))


func _draw() -> void:
	var schrift := get_theme_default_font()
	var breite := size.x
	draw_string(schrift, Vector2(0, 15), String(def.get("titel", "")), HORIZONTAL_ALIGNMENT_LEFT, breite, 14, HELL)
	var reihen: Array = def["reihen"]
	if reihen.size() > 1:  # Legende: Linienstück + Name in Textfarbe
		var x := 0.0
		for i in reihen.size():
			draw_line(Vector2(x, 29), Vector2(x + 12, 29), FARBEN[i], 3.0)
			var name := String(reihen[i][1])
			draw_string(schrift, Vector2(x + 16, 33), name, HORIZONTAL_ALIGNMENT_LEFT, -1, 12, LEISE)
			x += 16 + schrift.get_string_size(name, HORIZONTAL_ALIGNMENT_LEFT, -1, 12).x + 12
	var oben: float = _kopf + RAND["oben"]
	var innen_h: float = HOEHE - RAND["oben"] - RAND["unten"]
	var links: float = RAND["links"]
	var rechts: float = breite - RAND["rechts"]
	var von := _von()
	var bis := _bis()

	var hoechst := float(def.get("max", 0.0))
	if hoechst <= 0.0:
		hoechst = 1.0
		for p in punkte:
			for r in reihen:
				hoechst = maxf(hoechst, _wert(p, r[0]))
	var anzahl := maxf(1.0, hoechst) if def.get("ganz", false) and hoechst < 4.0 else 3.0
	var y_werte := _schritte(hoechst, anzahl)
	var y_max: float = y_werte[-1]
	var y := func(v: float) -> float: return oben + innen_h - v / y_max * innen_h

	# Winter als zartes Band
	var jahr_t := TAGE_JAHR * TAG
	var w := int(floor(float(von) / jahr_t)) * jahr_t + 3 * TAGE_ZEIT * TAG
	while w < bis:
		var a := maxi(von, w)
		var b := mini(bis, w + TAGE_ZEIT * TAG)
		if b > a:
			draw_rect(Rect2(_x(a), oben, _x(b) - _x(a), innen_h), Color(0.6, 0.75, 0.95, 0.08))
		w += jahr_t
	# Hilfslinien und Achsentexte
	for v in y_werte:
		var yy: float = y.call(v)
		draw_line(Vector2(links, yy), Vector2(rechts, yy), Color(1, 1, 1, 0.1), 1.0)
		var t := (zahl(v / 1000.0) + "k") if v >= 10000.0 else zahl(v)
		draw_string(schrift, Vector2(0, yy + 4), t, HORIZONTAL_ALIGNMENT_RIGHT, links - 5, 11, LEISE)
	var tage := float(bis - von) / TAG
	var schritt := 10 * TAGE_JAHR
	for k in [1, 2, 5, 10, 30, TAGE_ZEIT, TAGE_JAHR, 2 * TAGE_JAHR, 5 * TAGE_JAHR]:
		if tage / k <= 5.0:
			schritt = k
			break
	schritt *= TAG
	var t0 := int(ceil(float(von) / schritt)) * schritt
	while t0 <= bis:
		var text := _achsen_text(t0, schritt)
		var tb := schrift.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, 11).x
		var tx := clampf(_x(t0) - tb / 2.0, links - 10.0, breite - tb)
		draw_string(schrift, Vector2(tx, _kopf + HOEHE - 4), text, HORIZONTAL_ALIGNMENT_LEFT, -1, 11, LEISE)
		t0 += schritt
	# Eingriffe
	for e in eingriffe:
		var et := int(e.get("tick", -1))
		if et >= von and et <= bis:
			draw_dashed_line(Vector2(_x(et), oben), Vector2(_x(et), oben + innen_h), Color(GOLD, 0.7), 1.0, 3.0)
	# Linien; ganzzahlige Reihen als Treppe, fehlende Werte auslassen
	for i in reihen.size():
		var feld := String(reihen[i][0])
		var linie := PackedVector2Array()
		for p in punkte:
			if not p.has(feld):
				continue
			var px := _x(float(p["tick"]))
			var py: float = y.call(_wert(p, feld))
			if def.get("ganz", false) and not linie.is_empty():
				linie.append(Vector2(px, linie[-1].y))
			linie.append(Vector2(px, py))
		if linie.size() >= 2:
			draw_polyline(linie, FARBEN[i], 2.0, true)
		elif linie.size() == 1:
			draw_circle(linie[0], 2.0, FARBEN[i])
	# Fadenkreuz, Marken und Tooltip
	var tick := int(zustand["tick"])
	if tick < 0 or punkte.is_empty():
		return
	var p: Dictionary = {}
	for q in punkte:
		if int(q["tick"]) == tick:
			p = q
			break
	if p.is_empty():
		return
	var sx := _x(tick)
	draw_line(Vector2(sx, oben), Vector2(sx, oben + innen_h), Color(1, 1, 1, 0.45), 1.0)
	for i in reihen.size():
		draw_circle(Vector2(sx, y.call(_wert(p, reihen[i][0]))), 4.0, FARBEN[i])
	if zustand["quelle"] != self:
		return
	var zeilen: Array[String] = [zeit_text(tick)]
	for r in reihen:
		zeilen.append("%s  %s" % [zahl(_wert(p, r[0])), String(r[1])])
	var tw := 0.0
	for z in zeilen:
		tw = maxf(tw, schrift.get_string_size(z, HORIZONTAL_ALIGNMENT_LEFT, -1, 12).x + 18)
	var th := zeilen.size() * 15.0 + 6.0
	var kx := clampf(sx + 12.0, 0.0, breite - tw)
	if sx + 12.0 + tw > breite:
		kx = maxf(0.0, sx - 12.0 - tw)
	var kasten := Rect2(kx, oben, tw, th)
	draw_rect(kasten, Color(0.1, 0.07, 0.04, 0.94))
	draw_rect(kasten, Color(0.62, 0.48, 0.28), false, 1.0)
	for j in zeilen.size():
		var zy := oben + 15.0 + j * 15.0
		if j > 0:
			draw_line(Vector2(kx + 5, zy - 4), Vector2(kx + 13, zy - 4), FARBEN[j - 1], 3.0)
		draw_string(schrift, Vector2(kx + (16 if j > 0 else 6), zy), zeilen[j], HORIZONTAL_ALIGNMENT_LEFT, -1, 12, HELL if j > 0 else LEISE)


static func _achsen_text(tick: int, schritt: int) -> String:
	var tag := tick / TAG
	var jahr := tag / TAGE_JAHR + 1
	var im_jahr := tag % TAGE_JAHR + 1
	if schritt >= TAGE_JAHR * TAG:
		return "Jahr %d" % jahr
	if schritt >= TAGE_ZEIT * TAG:
		return "%s. J%d" % [String(JAHRESZEITEN[(im_jahr - 1) / TAGE_ZEIT]).substr(0, 3), jahr]
	return "Tag %d" % im_jahr
