// Rinde für liegende Stämme (Sitzstämme am Lagerfeuer): Längsrippen mit tiefen Furchen, von
// Querrissen in Platten geteilt (wie Eichenborke), ohne Bilddatei. Das Muster hängt an der Mesh-Lage (Zylinder,
// Achse = lokales y); das Relief entsteht aus den Bildschirm-Ableitungen der Höhe – läuft auch im
// Browser (Kompatibilität). Furchen weich statt haarfein, damit nichts flimmert.
shader_type spatial;
render_mode diffuse_burley;

uniform vec3 farbe : source_color = vec3(0.36, 0.27, 0.19);
uniform float tiefe = 0.6;  // wie dunkel die Furchen sind
uniform float relief = 0.025;  // Tiefe der Furchen in Metern (fürs Licht)
uniform float saat = 0.0;  // je Stamm anders

varying vec3 lage;

void vertex() {
	lage = VERTEX;
}

float zufall(vec3 p) {
	p = fract(p * 0.3183099 + vec3(0.1, 0.2, 0.3));
	p *= 17.0;
	return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}

float rauschen(vec3 x) {
	vec3 i = floor(x);
	vec3 f = fract(x);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(mix(zufall(i), zufall(i + vec3(1, 0, 0)), f.x),
				   mix(zufall(i + vec3(0, 1, 0)), zufall(i + vec3(1, 1, 0)), f.x), f.y),
			   mix(mix(zufall(i + vec3(0, 0, 1)), zufall(i + vec3(1, 0, 1)), f.x),
				   mix(zufall(i + vec3(0, 1, 1)), zufall(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}

// Höhe der Borke 0 (Furche) … 1 (Platte): RIPPEN Längsrippen rund um den Stamm, leicht gewellt,
// dazwischen schmale Furchen; Querrisse teilen jede Rippe in Platten unterschiedlicher Höhe.
const float RIPPEN = 16.0;

float borke(vec3 p) {
	vec2 rund = normalize(p.xz + vec2(1e-5));
	float winkel = atan(rund.y, rund.x);
	// kräftige Wellung entlang des Stamms (nahtlos, weil aus `rund` statt aus dem Winkel): die
	// Rippen schlängeln sich, laufen zusammen und teilen sich
	float welle = rauschen(vec3(rund * 1.4, p.y * 1.5 + saat)) * 5.0
		+ rauschen(vec3(rund * 3.5, p.y * 4.0 + saat)) * 1.6
		+ rauschen(vec3(rund * 7.0, p.y * 9.0)) * 0.5;
	float lauf = winkel * RIPPEN + welle;
	// Rippenbreite schwankt: mal breite Platten, mal tiefe, breite Furchen
	float breite = rauschen(vec3(rund * 2.5, p.y * 2.0 + saat * 0.7)) - 0.5;
	float rippe = smoothstep(-0.85 + breite * 0.9, 0.1 + breite * 0.6, sin(lauf));
	// welche Rippe – je Rippe eigene, unregelmäßige Risse und Plattenhöhen
	float nr = floor(lauf / 6.2831853 + 0.25);
	float versatz = zufall(vec3(nr, saat, 3.0));
	float takt = p.y * (1.4 + versatz * 1.8) + versatz * 7.0 + rauschen(vec3(rund * 4.0, p.y * 3.0)) * 0.8;
	float riss_lage = fract(takt);
	float riss = 1.0 - smoothstep(0.0, 0.05, min(riss_lage, 1.0 - riss_lage));
	float platte = zufall(vec3(nr, floor(takt), saat));
	float fein = rauschen(vec3(rund * 20.0, p.y * 12.0));
	return clamp(rippe * (0.65 + platte * 0.35) - riss * 0.4 * rippe + (fein - 0.5) * 0.2, 0.0, 1.0);
}

void fragment() {
	float h = borke(lage);
	// Gegen Flimmern in der Ferne: je mehr Stamm ein Bildpunkt abdeckt, desto weicher das Muster
	float schaerfe = 1.0 - smoothstep(0.004, 0.025, length(fwidth(lage)));
	h = mix(0.55, h, 0.3 + 0.7 * schaerfe);
	// Rippen leicht grau-heller (verwittert), Furchen dunkel und warm
	vec3 hell = mix(farbe, vec3(0.46, 0.42, 0.38), 0.12) * 1.12;
	vec3 dunkel = farbe * (1.0 - tiefe);
	ALBEDO = mix(dunkel, hell, smoothstep(0.05, 0.6, h));
	ROUGHNESS = 0.95;
	// Relief aus den Ableitungen (Mikkelsen, „bump mapping unparametrized surfaces“)
	vec3 dpdx = dFdx(VERTEX);
	vec3 dpdy = dFdy(VERTEX);
	vec3 r1 = cross(dpdy, NORMAL);
	vec3 r2 = cross(NORMAL, dpdx);
	float det = dot(dpdx, r1);
	vec3 grad = sign(det) * (dFdx(h * relief * schaerfe) * r1 + dFdy(h * relief * schaerfe) * r2);
	NORMAL = normalize(abs(det) * NORMAL - grad);
}
