shader_type spatial;
// Dichtes Gras um die Kamera (welt/gras.gd). Die Büschel liegen in einem Quadrat von `kachel` Metern;
// der Shader schiebt jedes Büschel um ganze Kachelbreiten, so dass es immer in der Nähe des
// Blickpunkts liegt, aber an seiner festen Stelle in der Welt bleibt (nichts „schwimmt“ mit).
// Wo kein Gras wachsen soll (Wege, Äcker, Wasser, Gebäude), sagt die Maske: dann Höhe 0.
// Die Farbe folgt dem Boden (gleiches Rauschen wie boden.gdshader), damit Halme und Boden
// ineinander übergehen. Läuft auch im Renderer „Kompatibilität“.
render_mode cull_disabled, world_vertex_coords;

uniform sampler2D maske : filter_linear, repeat_disable;  // 1 = Wiese, 0 = kein Gras (je Kartenfeld)
uniform sampler2D farbe : source_color, filter_linear, repeat_disable;  // Bodenfarbe je Kartenfeld
uniform sampler2D rauschen : filter_linear_mipmap, repeat_enable;
uniform vec2 felder = vec2(64.0, 64.0);
uniform vec3 mitte = vec3(0.0);  // Blickpunkt der Kamera
uniform float kachel = 80.0;
uniform float sichtweite = 30.0;  // ab hier ausblenden
uniform float wind = 1.0;

uniform vec3 wiese_hell : source_color = vec3(0.56, 0.66, 0.25);
uniform vec3 wiese_dunkel : source_color = vec3(0.29, 0.43, 0.15);
uniform vec3 wiese_gelb : source_color = vec3(0.68, 0.64, 0.27);

varying vec3 grund;
varying float spitze;

float rausch(vec2 p) {
	return textureLod(rauschen, p, 0.0).r;
}

void vertex() {
	vec3 ursprung = MODEL_MATRIX[3].xyz;  // Fußpunkt des Büschels (Instanz)
	vec2 ecke = mitte.xz - vec2(kachel * 0.5);
	vec2 ziel = ecke + mod(ursprung.xz - ecke, vec2(kachel));
	vec2 verschub = ziel - ursprung.xz;

	vec2 feld = ziel / 2.5;
	float m = textureLod(maske, feld / felder, 0.0).r;
	float abstand = length(ziel - mitte.xz);
	float rand = 1.0 - smoothstep(sichtweite * 0.7, sichtweite, abstand);
	// am Rand der Wiese und in der Ferne kürzer statt plötzlich weg
	float h = smoothstep(0.35, 0.75, m + (rausch(feld * 0.9) - 0.5) * 0.3) * rand;

	vec3 v = VERTEX - ursprung;
	spitze = clamp(v.y / 0.5, 0.0, 1.0);
	v.y *= h;
	v.xz *= mix(0.4, 1.0, h);
	// Wind: langsame Wellen über die Wiese, nach oben stärker
	float zeit = TIME * 1.3;
	float welle = sin(zeit + ziel.x * 0.18 + ziel.y * 0.11) * 0.6 + sin(zeit * 2.3 + ziel.x * 0.7) * 0.25;
	float boe = rausch(ziel * 0.02 + vec2(TIME * 0.03, 0.0));
	v.x += welle * (0.05 + boe * 0.09) * wind * spitze * spitze * h;
	v.z += welle * 0.03 * wind * spitze * spitze * h;
	VERTEX = ursprung + vec3(verschub.x, 0.0, verschub.y) + v;
	NORMAL = vec3(0.0, 1.0, 0.0);  // wie der Boden beleuchten: Halme verschwimmen mit der Wiese

	// Farbe der Wiese an dieser Stelle (wie boden.gdshader, ohne Verwellen)
	vec3 karte = textureLod(farbe, feld / felder, 0.0).rgb;
	float gross = rausch(feld * 0.045);
	float mittel = rausch(feld * 0.17 + vec2(0.3, 0.8));
	vec3 w = mix(wiese_dunkel, wiese_hell, smoothstep(0.3, 0.72, gross));
	w = mix(w, wiese_gelb, smoothstep(0.55, 0.85, mittel) * 0.45);
	w *= clamp(karte / vec3(0.43, 0.56, 0.21), vec3(0.5), vec3(1.2));
	grund = w * (0.9 + 0.2 * rausch(ziel * 0.9));
}

void fragment() {
	// unten wie der Boden (etwas dunkler im Schatten der Halme), Spitzen heller und gelblicher
	vec3 c = mix(grund * 0.8, grund * 1.15 + vec3(0.03, 0.035, 0.0), spitze);
	ALBEDO = c;
	// beide Seiten wie der Boden beleuchten (sonst ist die Rückseite dunkel)
	NORMAL = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
	ROUGHNESS = 0.9;
	SPECULAR = 0.15;
	BACKLIGHT = vec3(0.25, 0.3, 0.1) * spitze;  // Gegenlicht schimmert durch die Halme
}
