extends Node3D
## 3D-Ansicht der laufenden Simulation (docs/schnittstelle.md).
##
## 1. GET /api/karte → Gelände und Orte (gelaende.gd)
## 2. WebSocket /api/live → "hallo", dann "takt": Bewohner (bewohner.gd), Felder, Leisten, Licht
## Bricht die Verbindung ab: neu verbinden nach 0,5 s, dann verdoppelt bis 10 s.
##
## Kommandozeile (nach `--`):
##   --server=host:port        (Standard localhost:8000; im Browser: der Server, von dem die Seite kommt)
##   --auswahl=<id>            Bewohner auswählen
##   --schrift=1.5             Größe von Schrift und Leisten (Standard 1.25, im Browser: ?schrift=1.5)
##   --bildrate=0              Bildratenbremse ändern (Standard 30, 0 = keine – zum Messen)
##   --gras=0.5                Dichte des Grases 0…1 (Standard 1, im Browser 0,25 bzw. ?gras=0.5; 0 = aus)
##   --bildschirmfoto=pfad.png [--warten=3] [--mitte=fx,fy] [--abstand=55] [--winkel=-30] [--neigung=42]

const Gelaende := preload("res://welt/gelaende.gd")
const FELD := 2.5

var server := "localhost:8000"
var _server_angegeben := false
var _schrift := SCHRIFT_STANDARD
var _basis := ""  # http(s)://host:port[/pfad] – daraus werden HTTP- und WebSocket-Adressen
var auswahl := -1
# Browser: viele Geräte sind schwach (Tablet, Laptop mit Onboard-Grafik) → weniger Gras
var _gras := 0.25 if OS.has_feature("web") else 1.0

@onready var gelaende: Node3D = $Gelaende
@onready var bewohner: Node3D = $Bewohner
@onready var oberflaeche: CanvasLayer = $Oberflaeche
@onready var kamera: Camera3D = $Kamera
@onready var sprechblasen: CanvasLayer = $Sprechblasen
var bedienung: CanvasLayer  # Steuern und God Mode (bedienung.gd)
var personen: CanvasLayer  # Bewohnerliste und Profil (personen.gd)
var reiter: CanvasLayer  # rechts: Ereignisse, Statistik, Gesellschaft, KI (reiter.gd)

var _http: HTTPRequest
var _http_regeln: HTTPRequest
var _http_profil: HTTPRequest
var _profil_laeuft := false
var _profil_id := -1  # für wen `personen.details` gilt
var _naechstes_profil := 0.0
var _regeln_laeuft := false
var _regeln_faellig := true  # beim Start einmal holen
var _naechste_regeln := 0.0
var _ws := WebSocketPeer.new()
var _karte_da := false
var _verbunden := false
var _versucht := false
var _pause := 0.5
var _naechster_versuch := 0.0
var _letzter_takt := 0
var _intervall := 0.2

var _sonne: DirectionalLight3D
var _mond: DirectionalLight3D
var _env: Environment
var _himmel: ProceduralSkyMaterial
var _ziel_stunde := 15.0
var _stunde := 15.0
var _kompatibel := false  # Renderer „Kompatibilität“ (Browser): eigene Belichtung bei Tag
var _feste_stunde := -1.0  # --stunde=12: Tageszeit festhalten (Bildschirmfotos, Lichtvergleich)
var _stunden_je_s := 0.0  # Simulationsstunden je echter Sekunde (0 = pausiert oder „maximal“)

var _foto := ""
var _reiter_start := ""  # --reiter=statistik: mit diesem Reiter starten (Bildschirmfotos)
var _foto_warten := 3.0
var _foto_ab := -1.0


func _ready() -> void:
	RenderingServer.viewport_set_measure_render_time(get_viewport().get_viewport_rid(), true)
	_argumente()
	_basis_bestimmen()
	bedienung = preload("res://welt/bedienung.gd").new()
	bedienung.basis = _basis
	add_child(bedienung)
	bedienung.status_neu.connect(func(s): oberflaeche.status_zeigen(s))
	personen = preload("res://welt/personen.gd").new()
	personen.bedienung = bedienung
	add_child(personen)
	personen.waehlen.connect(_waehlen)
	personen.profil_veraltet.connect(func(): _naechstes_profil = 0.0)
	oberflaeche.liste_umschalten.connect(personen.liste_umschalten)
	reiter = preload("res://welt/reiter.gd").new()
	reiter.bedienung = bedienung
	add_child(reiter)
	reiter.waehlen.connect(_waehlen)
	if _reiter_start != "":
		reiter.call_deferred("_reiter_zeigen", _reiter_start)
	_oberflaeche_skalieren()
	_bildrate_begrenzen(true)
	sprechblasen.angeklickt.connect(_im_bild_waehlen)
	kamera._setzen()
	_licht_und_himmel()
	bewohner.gelaende = gelaende
	personen.orte = gelaende.orte  # Namen von Zielen und Schlafplätzen im Profil
	personen.leute = bewohner.daten  # Liste; Namen von Partner und Eltern
	reiter.leute = bewohner.daten  # Namen, Schlafplätze
	sprechblasen.bewohner = bewohner
	sprechblasen.kamera = kamera
	_http = HTTPRequest.new()
	_http.timeout = 5.0  # sonst wartet die Anzeige ewig auf einen Server, der nicht läuft
	add_child(_http)
	_http.request_completed.connect(_karte_geladen)
	_http_regeln = HTTPRequest.new()
	add_child(_http_regeln)
	_http_regeln.request_completed.connect(_regeln_geladen)
	_http_profil = HTTPRequest.new()
	add_child(_http_profil)
	_http_profil.request_completed.connect(_profil_geladen)
	_karte_laden()


func _argumente() -> void:
	_argumente_lesen()
	# Godot versucht bei „localhost“ zuerst IPv6 (::1) und hängt dann bei weiteren Anfragen im
	# Verbindungsaufbau, wenn der Server nur auf 127.0.0.1 lauscht (eden server) → gleich IPv4
	if server.begins_with("localhost:") or server == "localhost":
		server = server.replace("localhost", "127.0.0.1")


func _argumente_lesen() -> void:
	for arg in OS.get_cmdline_user_args():
		var wert := arg.get_slice("=", 1)
		if arg.begins_with("--server="):
			server = wert
			_server_angegeben = true
		elif arg.begins_with("--schrift="):
			_schrift = clampf(float(wert), 0.5, 4.0)
		elif arg.begins_with("--bildrate="):
			_bildrate = maxi(0, int(wert))
		elif arg.begins_with("--gras="):
			_gras = clampf(float(wert), 0.0, 1.0)
		elif arg.begins_with("--reiter="):
			_reiter_start = wert
		elif arg.begins_with("--auswahl="):
			auswahl = int(wert)
		elif arg.begins_with("--bildschirmfoto="):
			_foto = wert
		elif arg.begins_with("--stunde="):
			_feste_stunde = fposmod(float(wert), 24.0)
			_stunde = _feste_stunde
			_ziel_stunde = _feste_stunde
		elif arg.begins_with("--warten="):
			_foto_warten = float(wert)
		elif arg.begins_with("--mitte="):
			kamera.ziel = Vector3(float(wert.get_slice(",", 0)) * FELD, 0, float(wert.get_slice(",", 1)) * FELD)
		elif arg.begins_with("--abstand="):
			kamera.abstand = float(wert)
		elif arg.begins_with("--winkel="):
			kamera.winkel = deg_to_rad(float(wert))
		elif arg.begins_with("--neigung="):
			kamera.neigung = deg_to_rad(float(wert))


# --- Größe der Oberfläche ----------------------------------------------------------------------
## Schrift und Leisten wachsen mit der Pixeldichte des Bildschirms (Laptop, Tablet, Handy zeichnen
## mit 2–3 Bildpunkten je Punkt – sonst wäre alles halb so groß) und sind etwas größer als 1:1.
## Im Browser mit ?schrift=1.5 an der Adresse einstellbar, am Desktop mit --schrift=1.5.
## Umgesetzt über die Stretch-Größe (project.godot: stretch/mode = canvas_items): So bleiben
## Oberfläche und 3D-Projektion (Sprechblasen, Anklicken) in denselben Koordinaten.
const SCHRIFT_STANDARD := 1.25
const MIN_BREITE := 1400.0  # so breit (in Oberflächen-Punkten) passen die Leisten oben nebeneinander

var _dichte := 1.0

func _oberflaeche_skalieren() -> void:
	if OS.has_feature("web"):
		_dichte = float(JavaScriptBridge.eval("window.devicePixelRatio || 1"))
		var wunsch = JavaScriptBridge.eval("new URLSearchParams(location.search).get('schrift')")
		if wunsch != null and str(wunsch).is_valid_float():
			_schrift = clampf(float(str(wunsch)), 0.5, 4.0)
		var gras = JavaScriptBridge.eval("new URLSearchParams(location.search).get('gras')")
		if gras != null and str(gras).is_valid_float():
			_gras = clampf(float(str(gras)), 0.0, 1.0)
	else:
		_dichte = DisplayServer.screen_get_scale()
	_dichte = maxf(_dichte, 1.0)
	get_window().size_changed.connect(_groesse_anpassen)
	_groesse_anpassen()


func _groesse_anpassen() -> void:
	var fenster := get_window()
	var groesse := Vector2(fenster.size)
	if groesse.x < 1.0 or groesse.y < 1.0:
		return
	var faktor := clampf(minf(_dichte * _schrift, groesse.x / MIN_BREITE), 0.5, 4.0)
	fenster.content_scale_factor = 1.0
	fenster.content_scale_size = Vector2i((groesse / faktor).round())


# --- Bildrate --------------------------------------------------------------------------------
## Das Dorf ändert sich langsam: 30 Bilder/s genügen (sonst 60–144 und ein lauter Lüfter).
## Ohne Fokus (anderes Fenster vorn) nur noch 8 Bilder/s.
const BILDRATE := 30
const BILDRATE_HINTERGRUND := 8
var _bildrate := BILDRATE

func _bildrate_begrenzen(vorn: bool) -> void:
	if _bildrate != BILDRATE:  # von der Kommandozeile: gilt immer (Messen)
		Engine.max_fps = _bildrate
		if _bildrate == 0:
			DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
		return
	Engine.max_fps = BILDRATE if vorn else BILDRATE_HINTERGRUND


func _notification(was: int) -> void:
	if was == NOTIFICATION_APPLICATION_FOCUS_OUT:
		_bildrate_begrenzen(false)
	elif was == NOTIFICATION_APPLICATION_FOCUS_IN:
		_bildrate_begrenzen(true)


# --- Verbindung ------------------------------------------------------------------------------
func _basis_bestimmen() -> void:
	# Im Browser (Web-Export unter …/3d/): denselben Server nehmen, von dem die Seite kommt –
	# auch hinter HTTPS oder einem Reverse Proxy mit Unterpfad.
	if OS.has_feature("web") and not _server_angegeben:
		_basis = str(JavaScriptBridge.eval("location.href.split('/3d/')[0].split('?')[0].split('#')[0]"))
		server = _basis.get_slice("://", 1)
	else:
		_basis = "http://" + server


func _ws_basis() -> String:
	return ("wss" if _basis.begins_with("https") else "ws") + _basis.substr(_basis.find("://"))


func _karte_laden() -> void:
	oberflaeche.verbindung("Lade Karte von %s …" % server)
	var fehler := _http.request(_basis + "/api/karte")
	if fehler != OK:
		_spaeter_neu("Anfrage nicht möglich (%d)" % fehler)


func _karte_geladen(ergebnis: int, code: int, _kopf: PackedStringArray, inhalt: PackedByteArray) -> void:
	if ergebnis != HTTPRequest.RESULT_SUCCESS or code != 200:
		if code == 0:
			_spaeter_neu("Kein Eden-Server unter %s – läuft „eden server“? (Andere Adresse: -- --server=host:port)" % server)
		else:
			_spaeter_neu("Karte nicht erreichbar (Ergebnis %d, HTTP %d)" % [ergebnis, code])
		return
	var karte = JSON.parse_string(inhalt.get_string_from_utf8())
	if typeof(karte) != TYPE_DICTIONARY:
		_spaeter_neu("Karte unlesbar")
		return
	gelaende.gras_dichte = _gras
	gelaende.aufbauen(karte)
	_karte_da = true
	var w := float(karte["breite"]) * FELD
	var h := float(karte["hoehe"]) * FELD
	kamera.grenze_min = Vector3(0, 0, 0)
	kamera.grenze_max = Vector3(w, 0, h)
	if kamera.ziel == Vector3.ZERO:
		kamera.ziel = _dorfmitte(karte)
	kamera._setzen()
	_pause = 0.5
	_verbinden()
	bedienung.start()


func _dorfmitte(karte: Dictionary) -> Vector3:
	var summe := Vector3.ZERO
	var n := 0
	for o in karte["orte"]:
		if o["art"] in ["brunnen", "lager", "schlafplatz"]:
			summe += Vector3((float(o["x"]) + 0.5) * FELD, 0, (float(o["y"]) + 0.5) * FELD)
			n += 1
	return summe / n if n > 0 else Vector3(float(karte["breite"]) * FELD / 2, 0, float(karte["hoehe"]) * FELD / 2)


func _verbinden() -> void:
	_ws = WebSocketPeer.new()
	_ws.inbound_buffer_size = 4 * 1024 * 1024
	_versucht = true
	var fehler := _ws.connect_to_url(_ws_basis() + "/api/live")
	if fehler != OK:
		_spaeter_neu("Live-Verbindung nicht möglich (%d)" % fehler)
	else:
		oberflaeche.verbindung("Verbinde mit %s/api/live …" % _ws_basis())


func _spaeter_neu(grund: String) -> void:
	_verbunden = false
	_versucht = false
	_naechster_versuch = Time.get_ticks_msec() / 1000.0 + _pause
	oberflaeche.verbindung("%s – neuer Versuch in %.1f s" % [grund, _pause])
	_pause = min(_pause * 2.0, 10.0)


func _verbindung_pflegen() -> void:
	var jetzt := Time.get_ticks_msec() / 1000.0
	if not _versucht:
		if _naechster_versuch > 0.0 and jetzt >= _naechster_versuch:
			_naechster_versuch = 0.0
			if _karte_da:
				_verbinden()
			else:
				_karte_laden()
		return
	_ws.poll()
	match _ws.get_ready_state():
		WebSocketPeer.STATE_OPEN:
			if not _verbunden:
				_verbunden = true
				_pause = 0.5
				oberflaeche.verbindung("Verbunden mit %s · Linksklick: Bewohner wählen · W/A/S/D, Q/E, Maus: Kamera" % server)
			while _ws.get_available_packet_count() > 0:
				var daten = JSON.parse_string(_ws.get_packet().get_string_from_utf8())
				if typeof(daten) == TYPE_DICTIONARY:
					_nachricht(daten)
		WebSocketPeer.STATE_CLOSED:
			_spaeter_neu("Verbindung getrennt (%d)" % _ws.get_close_code())


func _nachricht(n: Dictionary) -> void:
	var typ := String(n.get("typ", ""))
	if typ != "hallo" and typ != "takt":
		return  # unbekannte Nachrichten ignorieren
	var jetzt := Time.get_ticks_msec()
	if _letzter_takt > 0:
		_intervall = lerpf(_intervall, (jetzt - _letzter_takt) / 1000.0, 0.3)
	_letzter_takt = jetzt
	var status: Dictionary = n.get("status", {})
	_ziel_stunde = float(status.get("stunde", _ziel_stunde))
	if typ == "hallo":
		_stunde = _ziel_stunde
	_stunden_je_s = 0.0 if status.get("pausiert", false) else float(status.get("tempo", 0.0))
	if _feste_stunde >= 0.0:
		_ziel_stunde = _feste_stunde
		_stunde = _feste_stunde
		_stunden_je_s = 0.0
	# Gleiten bis zum nächsten Takt: Ein Takt ist eine Simulationsstunde, also 1/tempo Sekunden
	# (bei 1 Tag/Std. 150 s). Bei „maximal“ (tempo 0) der gemessene Abstand der Nachrichten.
	var tempo := float(status.get("tempo", 0.0))
	var takt_dauer := 1.0 / tempo if tempo > 0.0 else _intervall
	bewohner.aktualisieren(n.get("bewohner", []), clampf(takt_dauer * 1.05, 0.12, 900.0))
	sprechblasen.takt(n.get("bewohner", []))
	gelaende.felder_aktualisieren(n.get("felder", {}), String(status.get("jahreszeit", "")))
	if typeof(n.get("bauten")) == TYPE_DICTIONARY:
		gelaende.gebaeude_aktualisieren(n["bauten"])
	oberflaeche.status_zeigen(status, n.get("lager", {}))
	bedienung.status_setzen(status)
	gelaende.lager_aktualisieren(n.get("lager", {}))
	_drinnen()
	reiter.takt(n, typ == "hallo")
	sprechblasen.ereignisse(n.get("ereignisse", []))
	for e in n.get("ereignisse", []):
		if String(e.get("art", "")) in ["regel", "versammlung"]:
			_regeln_faellig = true
	if auswahl >= 0:
		_auswaehlen(auswahl)
	if _foto != "" and _foto_ab < 0.0:
		_foto_ab = Time.get_ticks_msec() / 1000.0 + _foto_warten


## Wer schläft in welchem Gebäude? Nachts leuchtet es dort warm.
func _drinnen() -> void:
	var schlafende := {}
	for id in bewohner.daten:
		var b: Dictionary = bewohner.daten[id]
		var ziel = b.get("ziel")
		if ziel != null and String(b.get("taetigkeit", "")) in ["schlafen", "ruhen"] and gelaende.gebaeude.has(int(ziel)):
			schlafende[int(ziel)] = schlafende.get(int(ziel), 0) + 1
	var h := _ziel_stunde
	var nacht := 1.0 - smoothstep(5.0, 7.0, h) + smoothstep(19.0, 21.0, h)
	gelaende.drinnen_aktualisieren(schlafende, clampf(nacht, 0.0, 1.0))


# --- Regeln und Versammlungen (GET /api/regeln) ----------------------------------------------
## Holen, wenn sich etwas geändert hat, und alle 2 s, solange jemand auf einer Versammlung ist.
func _regeln_pflegen() -> void:
	if not _verbunden or _regeln_laeuft:
		return
	var jetzt := Time.get_ticks_msec() / 1000.0
	if not _regeln_faellig:
		if jetzt < _naechste_regeln:
			return
		var versammelt := false
		for id in bewohner.daten:
			if String(bewohner.daten[id].get("taetigkeit", "")) == "versammlung":
				versammelt = true
				break
		if not versammelt:
			return
	_regeln_faellig = false
	_naechste_regeln = jetzt + 2.0
	if _http_regeln.request(_basis + "/api/regeln") == OK:
		_regeln_laeuft = true


func _regeln_geladen(ergebnis: int, code: int, _kopf: PackedStringArray, inhalt: PackedByteArray) -> void:
	_regeln_laeuft = false
	if ergebnis != HTTPRequest.RESULT_SUCCESS or code != 200:
		return  # ältere Server ohne /api/regeln: einfach nichts zeigen
	var g = JSON.parse_string(inhalt.get_string_from_utf8())
	if typeof(g) != TYPE_DICTIONARY:
		return
	var namen := {}  # nur für ältere Server ohne `reden[].id`
	for id in bewohner.daten:
		namen[String(bewohner.daten[id].get("name", ""))] = id
	sprechblasen.versammlungen(g.get("versammlungen", []), namen)
	reiter.regeln_zeigen(g)


# --- Auswahl ---------------------------------------------------------------------------------
func _auswaehlen(id: int) -> void:
	for k in bewohner.figuren:
		bewohner.figuren[k].ausgewaehlt = k == id
	auswahl = id
	if id != _profil_id:
		_profil_id = id
		personen.details = {}
		_naechstes_profil = 0.0  # gleich holen
	bewohner.markieren(id)
	reiter.auswahl_setzen(id)
	personen.profil_zeigen(id, sprechblasen.gesagt.get(id, ""))


## Aus Liste und Profil: auswählen (-1 = keinen) und auf Wunsch die Kamera hinfahren.
func _waehlen(id: int, zentrieren: bool) -> void:
	_auswaehlen(id)
	if zentrieren and bewohner.daten.has(id):
		var f: Node3D = bewohner.figuren.get(id)
		var b: Dictionary = bewohner.daten[id]
		if f:
			kamera.verfolgen(f)  # gleitet hin und folgt
		else:
			kamera.hinfahren(Vector3(float(b.get("x", 0)) * FELD, 0, float(b.get("y", 0)) * FELD))
	elif id < 0:
		kamera.verfolgen(null)


## Familie, Fertigkeiten, Denken, Modell und eigene Ereignisse stehen nur im Profil
## (GET /api/bewohner/{id}): alle 3 s holen,
## solange jemand ausgewählt ist.
func _profil_pflegen() -> void:
	if auswahl < 0 or not _verbunden or _profil_laeuft:
		return
	var jetzt := Time.get_ticks_msec() / 1000.0
	if jetzt < _naechstes_profil:
		return
	_naechstes_profil = jetzt + 3.0
	if _http_profil.request("%s/api/bewohner/%d?ereignisse=15" % [_basis, auswahl]) == OK:
		_profil_laeuft = true


func _profil_geladen(ergebnis: int, code: int, _kopf: PackedStringArray, inhalt: PackedByteArray) -> void:
	_profil_laeuft = false
	if ergebnis != HTTPRequest.RESULT_SUCCESS or code != 200:
		return
	var d = JSON.parse_string(inhalt.get_string_from_utf8())
	if typeof(d) == TYPE_DICTIONARY and int(d.get("id", -1)) == auswahl:
		personen.details = d


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
		_im_bild_waehlen(bewohner.am_bildschirm(kamera, event.position))


## Im 3D-Bild angeklickt (Figur oder Sprechblase): auswählen und mit der Kamera folgen;
## ins Leere geklickt: abwählen, die Kamera bleibt stehen.
func _im_bild_waehlen(id: int) -> void:
	_auswaehlen(id)
	kamera.verfolgen(bewohner.figuren.get(id) if id >= 0 else null)


# --- Licht -----------------------------------------------------------------------------------
## Tageszeit zwischen den Takten weiterlaufen lassen: Der Server meldet nur volle Stunden (ein Takt
## = eine Simulationsstunde). Sonne und Schatten wandern deshalb im Tempo der Simulation weiter,
## höchstens bis zur nächsten vollen Stunde; kommt ein Takt, wird weich aufgeholt.
func _uhr_fortschreiben(delta: float) -> void:
	var vor := fposmod(_stunde - _ziel_stunde, 24.0)  # wie weit die Anzeige dem letzten Takt voraus ist
	if vor > 12.0:
		vor -= 24.0
	if _stunden_je_s <= 0.0 or _stunden_je_s > 20.0:
		# pausiert oder sehr schnell: zur gemeldeten Stunde gleiten wie bisher
		_stunde = fposmod(_stunde - vor * minf(1.0, delta * 5.0), 24.0)
	elif vor < -0.02:
		_stunde = fposmod(_stunde - vor * minf(1.0, delta * 3.0), 24.0)  # hinterher: aufholen
	elif vor < 1.0:
		_stunde = fposmod(_stunde + minf(_stunden_je_s * delta, 1.0 - vor), 24.0)


func _licht_und_himmel() -> void:
	_himmel = ProceduralSkyMaterial.new()
	var sky := Sky.new()
	sky.sky_material = _himmel
	_env = Environment.new()
	_env.background_mode = Environment.BG_SKY
	_env.sky = sky
	_env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	_env.tonemap_mode = Environment.TONE_MAPPER_AGX
	_env.tonemap_exposure = 1.1
	_kompatibel = RenderingServer.get_current_rendering_method() == "gl_compatibility"
	_env.ssao_enabled = true
	_env.ssao_radius = 1.5
	_env.ssao_intensity = 1.8
	_env.glow_enabled = true
	_env.glow_intensity = 0.5
	_env.glow_bloom = 0.04
	# Dunst zum Horizont wie im Zielbild: die Ferne wird warm und hell, die Nähe bleibt klar
	_env.fog_enabled = true
	_env.fog_density = 0.0024
	_env.fog_sun_scatter = 0.35
	_env.fog_aerial_perspective = 0.25
	_env.adjustment_enabled = true
	_env.adjustment_saturation = 1.22
	_env.adjustment_contrast = 1.06
	var we := WorldEnvironment.new()
	we.environment = _env
	add_child(we)
	_sonne = DirectionalLight3D.new()
	_sonne.shadow_enabled = true
	_sonne.directional_shadow_max_distance = 160.0
	add_child(_sonne)
	_mond = DirectionalLight3D.new()
	_mond.light_color = Color(0.55, 0.65, 0.95)
	_mond.shadow_enabled = true
	_mond.directional_shadow_max_distance = 120.0
	_mond.basis = Basis.looking_at(Vector3(0.4, -0.8, 0.45).normalized(), Vector3.UP)
	add_child(_mond)
	_licht(_stunde)


func _licht(h: float) -> void:
	# Tagbogen von 6 bis 20 Uhr; die Sonne läuft von +x (morgens) über −z (mittags) nach −x
	var t := (h - 6.0) / 14.0
	var hoehe := sin(PI * t) * deg_to_rad(58.0)
	var richtung := Vector3(cos(PI * t) * cos(hoehe), sin(hoehe), -sin(PI * t) * cos(hoehe))
	if richtung.y > -0.99:
		_sonne.basis = Basis.looking_at(-richtung.normalized(), Vector3.UP)
	var grad := rad_to_deg(hoehe)
	var tag := smoothstep(-4.0, 12.0, grad)
	var warm := smoothstep(4.0, 35.0, grad)
	# Heller Tag: weniger Licht und Belichtung, etwas mehr Sättigung – sonst bleicht AgX die
	# hellen Flächen aus (Gras und Wege wirkten blass, vor allem im Browser-Renderer).
	_sonne.light_energy = 1.55 * tag
	_sonne.light_color = Color(1.0, 0.55, 0.3).lerp(Color(1.0, 0.84, 0.62), warm)
	_sonne.visible = tag > 0.01
	_mond.light_energy = 0.5 * (1.0 - tag)
	_mond.visible = tag < 0.99
	_env.ambient_light_energy = 0.55
	# Der Browser-Renderer (Kompatibilität) wird bei gleichen Werten viel heller und reagiert fast
	# nur auf die Belichtung: 0,55 statt 0,9 ergibt am Mittag etwa dasselbe Bild wie Forward+.
	_env.tonemap_exposure = lerpf(1.1, 0.55 if _kompatibel else 0.9, warm)
	_env.adjustment_saturation = lerpf(1.22, 1.35, warm)
	_himmel.sky_top_color = Color(0.1, 0.13, 0.26).lerp(Color(0.42, 0.56, 0.74), tag)
	_himmel.sky_horizon_color = Color(0.2, 0.22, 0.34).lerp(Color(0.98, 0.78, 0.55), tag)
	_himmel.ground_horizon_color = Color(0.16, 0.17, 0.24).lerp(Color(0.85, 0.68, 0.48), tag)
	_himmel.ground_bottom_color = Color(0.04, 0.04, 0.06).lerp(Color(0.3, 0.26, 0.2), tag)
	_env.fog_light_color = Color(0.16, 0.19, 0.3).lerp(Color(0.98, 0.8, 0.56), tag)
	var zeit := Time.get_ticks_msec() / 1000.0
	for f in gelaende.feuer:
		var flackern := 0.85 + 0.15 * sin(zeit * 13.0) * sin(zeit * 7.3)
		f["licht"].light_energy = lerpf(0.6, 3.2, 1.0 - tag) * flackern
		f["flamme"].scale = Vector3(1, flackern, 1)


func _process(delta: float) -> void:
	_verbindung_pflegen()
	_regeln_pflegen()
	_profil_pflegen()
	_uhr_fortschreiben(delta)
	_licht(_stunde)
	personen.profil_zeigen(auswahl, sprechblasen.gesagt.get(auswahl, ""))
	if _foto_ab > 0.0 and Time.get_ticks_msec() / 1000.0 >= _foto_ab:
		_foto_ab = 1e20
		get_viewport().get_texture().get_image().save_png(_foto)
		print("Bildschirmfoto: ", _foto, " · ", Engine.get_frames_per_second(), " Bilder/s",
			" · %.2f ms je Bild (GPU)" % RenderingServer.viewport_get_measured_render_time_gpu(get_viewport().get_viewport_rid()))
		get_tree().quit()
