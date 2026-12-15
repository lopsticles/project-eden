shader_type spatial;
// Boden der ganzen Karte. Die Farbe je Feld kommt als kleines Bild (ein Bildpunkt je Kartenfeld);
// der Shader macht daraus einen gemalten Boden wie im Zielbild:
// - Grenzen zwischen Wiese, Weg, Platz und Acker werden mit Rauschen verwellt (keine Quadrate),
// - die Wiese bekommt große helle und dunkle Flecken und feine Körnung,
// - Wege und Plätze werden zur Mitte heller (ausgetreten), am Rand dunkler,
// - Äcker bekommen Furchen.
// Läuft auch im Renderer „Kompatibilität“ (Browser, WebGL 2).

uniform sampler2D farbe : source_color, filter_linear, repeat_disable;
// Art je Feld: r = Acker (1), g = Weg/Platz (1); weich hochgerechnet
uniform sampler2D art : filter_linear, repeat_disable;
uniform sampler2D rauschen : filter_linear_mipmap, repeat_enable;
uniform vec2 felder = vec2(64.0, 64.0);  // Kartengröße in Feldern
uniform float verwellen = 0.55;  // wie weit (in Feldern) die Grenzen ausfransen

uniform vec3 wiese_hell : source_color = vec3(0.56, 0.66, 0.25);
uniform vec3 wiese_dunkel : source_color = vec3(0.29, 0.43, 0.15);
uniform vec3 wiese_gelb : source_color = vec3(0.68, 0.64, 0.27);

varying vec3 welt_pos;

void vertex() {
	welt_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

float rausch(vec2 p) {
	return texture(rauschen, p).r;
}

void fragment() {
	vec2 feld = welt_pos.xz / 2.5;  // Position in Kartenfeldern
	// Grenzen verwellen: Farbe und Art an einer leicht verschobenen Stelle nachschlagen
	vec2 versatz = vec2(rausch(feld * 0.031) - 0.5, rausch(feld * 0.031 + vec2(0.37, 0.71)) - 0.5);
	versatz += 0.35 * vec2(rausch(feld * 0.13) - 0.5, rausch(feld * 0.13 + vec2(0.5, 0.2)) - 0.5);
	vec2 uv = (feld + versatz * verwellen * 2.0) / felder;
	vec3 grund = texture(farbe, uv).rgb;
	vec2 a = texture(art, uv).rg;
	float acker = smoothstep(0.35, 0.65, a.r);
	float weg = smoothstep(0.3, 0.6, a.g);
	float weg_mitte = smoothstep(0.6, 0.95, a.g);

	float gross = rausch(feld * 0.045);
	float mittel = rausch(feld * 0.17 + vec2(0.3, 0.8));
	float fein = rausch(feld * 1.9);
	float korn = rausch(feld * 7.0 + vec2(0.11, 0.53));

	// Wiese: Flecken in drei Grüntönen, dazu der Ton der Karte (Wald dunkler)
	float gruen = smoothstep(0.0, 0.07, grund.g - max(grund.r, grund.b));
	vec3 wiese = mix(wiese_dunkel, wiese_hell, smoothstep(0.3, 0.72, gross));
	wiese = mix(wiese, wiese_gelb, smoothstep(0.55, 0.85, mittel) * 0.45);
	wiese *= grund / vec3(0.43, 0.56, 0.21);  // Kartenfarbe „.“ = 1, Wald dunkler
	wiese *= 0.9 + 0.2 * fein;
	wiese *= 0.94 + 0.12 * korn;
	vec3 c = mix(grund * (0.92 + 0.16 * fein), wiese, gruen);

	// Wege und Platz: ausgetreten heller in der Mitte, Kiesel-Körnung
	vec3 erde = grund * (1.05 + 0.18 * weg_mitte) * (0.88 + 0.2 * fein) * (0.92 + 0.16 * korn);
	c = mix(c, erde, weg * (1.0 - acker));

	// Acker: Furchen (alle halben Felder) in Kartenrichtung, leicht gewellt
	float furche = sin((feld.y + (mittel - 0.5) * 0.3) * 6.2832 * 2.0) * 0.5 + 0.5;
	vec3 boden_acker = grund * mix(0.72, 1.12, smoothstep(0.2, 0.8, furche)) * (0.9 + 0.2 * fein);
	c = mix(c, boden_acker, acker);

	ALBEDO = c;
	ROUGHNESS = 1.0;
	SPECULAR = 0.2;
}
