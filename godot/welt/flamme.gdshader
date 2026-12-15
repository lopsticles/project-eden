shader_type spatial;
// Flammenzunge fürs Lagerfeuer (gelaende.gd: _lagerfeuer): ein Kegel, der im Shader flackert,
// sich windet und nach oben ausläuft. Leuchtet selbst (unshaded, additiv) – läuft auch im Browser.
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;

uniform float phase = 0.0;
uniform float hoehe = 1.0;  // Höhe des Kegels in Metern (für den Verlauf)
uniform vec3 unten : source_color = vec3(1.0, 0.35, 0.05);
uniform vec3 oben : source_color = vec3(1.0, 0.85, 0.35);
uniform float staerke = 2.2;

varying float h;

void vertex() {
	h = clamp(VERTEX.y / hoehe + 0.5, 0.0, 1.0);  // 0 unten, 1 Spitze
	float t = TIME * 6.0 + phase;
	float zucken = 0.85 + 0.15 * sin(t * 1.7) * sin(t * 0.63 + 1.0);
	VERTEX.y = (VERTEX.y + hoehe * 0.5) * zucken - hoehe * 0.5;
	// nach oben hin seitlich winden
	VERTEX.x += sin(t + h * 4.0) * 0.07 * h * h;
	VERTEX.z += cos(t * 0.8 + h * 3.0) * 0.06 * h * h;
}

void fragment() {
	// innen (dem Blick zugewandt) heller, am Rand weich auslaufend
	float rand = pow(abs(dot(NORMAL, VIEW)), 1.5);
	vec3 c = mix(unten, oben, smoothstep(0.0, 0.6, rand) * (1.0 - h * 0.5));
	float a = rand * (1.0 - smoothstep(0.45, 1.0, h));
	ALBEDO = c * staerke * a;
}
