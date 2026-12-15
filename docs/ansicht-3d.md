# 3D-Ansicht im Browser

Die Welt gibt es in zwei Ansichten, beide vom selben Server (`eden server`):

| Adresse | Ansicht | Für |
| --- | --- | --- |
| `http://<Server>:8000/3d/` | 3D-Dorf aus `godot/` (Godot-Web-Export) | Rechner, Laptops, neuere Tablets – braucht WebGL 2 |
| `http://<Server>:8000/2d` | leichte 2D-Karte mit Steuerung, Statistik, KI-Kosten | schwache Geräte, Steuern und Eingreifen |

`http://<Server>:8000/` führt zur 3D-Ansicht, sobald sie geholt ist – sonst zur 2D-Ansicht. Wer
lieber immer mit 2D startet (z. B. für ein altes Wandtablet), stellt in `config.toml` ein:

```toml
[server]
startseite = "2d"
```

Oben rechts in der 3D-Ansicht führt „2D-Ansicht“ hinüber, in der 2D-Ansicht „🧊 3D“ zurück.
Kann der Browser kein WebGL 2, springt die 3D-Seite von selbst zur 2D-Ansicht. Gesteuert
(Pause, Tempo, Eingriffe) wird in der 2D-Ansicht.

**Schriftgröße:** Schrift und Leisten der 3D-Ansicht wachsen mit der Pixeldichte des Bildschirms
und sind 1,25-fach vergrößert. Größer oder kleiner per Adresse, z. B. `…/3d/?schrift=1.6`
(0,5–4); am Desktop `--schrift=1.6`. Bei schmalen Fenstern wird automatisch so weit verkleinert,
dass die Leisten oben nebeneinander passen.

**Gras:** Im Browser wächst weniger dichtes Gras als am Desktop (ein Viertel), damit es auch auf
schwachen Geräten flüssig bleibt. Mehr oder weniger per Adresse, z. B. `…/3d/?gras=1` (0–1, 0 = aus).

## Holen – ohne Godot

Den Export baut GitHub Actions bei jeder Änderung unter `godot/` (`.github/workflows/ansicht-3d.yml`)
und legt ihn in den Git-Zweig **`ansicht-3d`**. Der Zweig hat immer nur einen Commit, damit das
Repository nicht mit jedem Bau um die Größe des Exports wächst. Nach dem Klonen (und nach jedem
Update) genügt:

```bash
.venv/bin/eden ansicht holen      # lädt nach eden/server/web3d/ (nicht eingecheckt)
```

Läuft der Server schon, danach neu starten. Ohne Git (Repository als ZIP geladen): den Zweig
`ansicht-3d` auf GitHub ebenfalls als ZIP laden und nach `eden/server/web3d/` entpacken.

## Selbst bauen (Godot 4.7)

Wer an `godot/` arbeitet und das Ergebnis im Browser sehen will, ohne auf CI zu warten: im
Godot-Editor *Projekt → Exportieren…* die Vorlage **Web** wählen (Exportvorlagen einmal über
*Editor → Exportvorlagen verwalten* laden) und exportieren – Ziel ist schon
`eden/server/web3d/index.html`. Oder auf der Kommandozeile:

```bash
godot --headless --path godot --export-release "Web" ../eden/server/web3d/index.html
```

Im Browser läuft Godot mit dem Renderer *Kompatibilität* (WebGL 2) statt *Forward+*: Licht und
Schatten sehen etwas einfacher aus als in der Desktop-Ansicht. Die Vorlage exportiert ohne
Threads – so braucht der Webserver keine besonderen Kopfzeilen (COOP/COEP) und es geht auch
hinter jedem Reverse Proxy. Texturen sind für Desktop (S3TC/BPTC) und Handy/Tablet (ETC2/ASTC)
dabei.

Godot verlangt im Browser eigentlich HTTPS („Secure Context“). Gebraucht wird das nur für Threads
und Ton (AudioWorklet) – beides nutzt die Ansicht im Browser nicht (`audio/driver/driver.web =
"Dummy"` in `project.godot`). Die Vorlage überspringt die Prüfung deshalb, und die Ansicht läuft auch
im Heimnetz unter `http://<IP>:8000`. Kommen später Geräusche dazu, braucht es dafür HTTPS.

## Auf einem Webserver

Der Export ist rund 30–50 MB groß (vor allem die Godot-Engine als WebAssembly). Im Heimnetz egal;
über das Internet lohnt ein Reverse Proxy mit Kompression (gzip/brotli für `.wasm`, `.pck`, `.js`).
Der Browser speichert die Dateien zwischen, beim zweiten Besuch lädt nur, was sich geändert hat.
Die 3D-Ansicht findet den Server von selbst (dieselbe Adresse wie die Seite, `https` → `wss`),
auch unter einem Unterpfad wie `https://example.org/eden/3d/`.
