shader_type spatial;
// Wasserfläche über der ganzen Karte; die Flussmaske (weich hochgerechnet) bestimmt, wo Wasser ist.
// So entstehen runde Ufer statt Treppenstufen aus einzelnen Feldern.
render_mode cull_disabled;

uniform sampler2D maske : filter_linear, repeat_disable;
uniform vec3 tief : source_color = vec3(0.16, 0.34, 0.42);
uniform vec3 flach : source_color = vec3(0.34, 0.56, 0.6);

void fragment() {
	float m = texture(maske, UV).r;
	float wasser = smoothstep(0.42, 0.55, m);
	if (wasser < 0.01) {
		discard;
	}
	// zur Mitte des Flusses dunkler, am Ufer heller
	float tiefe = smoothstep(0.55, 0.95, m);
	vec2 w = UV * 220.0 + vec2(TIME * 0.35, TIME * 0.2);
	float wellen = sin(w.x) * sin(w.y * 1.3) * 0.5 + 0.5;
	ALBEDO = mix(flach, tief, tiefe) + wellen * 0.03;
	ROUGHNESS = 0.08;
	METALLIC = 0.1;
	SPECULAR = 0.6;
	ALPHA = wasser * 0.92;
}
