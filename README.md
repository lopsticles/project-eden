# PROJECT EDEN

Eine dauerhafte KI-Zivilisation: 10–30 autonome Bewohner leben in einem mittelalterlichen
Dorf, bilden über Generationen eine eigene Gesellschaft – und jeder Bewohner kann von einem
anderen Sprachmodell gesteuert werden (lokal über Ollama oder über OpenRouter).

[**1.0 Beta 1 herunterladen**](https://github.com/lopsticles/project-eden/releases/tag/v1.0.0-beta.1) · [Film und Dorf](https://lopsticles.github.io/project-eden/) · [Film auf YouTube](https://www.youtube.com/watch?v=pSBYcDLnCEs) · [Installation und erste Welt](ERSTE-SCHRITTE.md) · [Eigener Server](docs/betrieb-selbst.md) · [Proxmox](docs/betrieb-proxmox.md)

## Wie füge ich KI-Modelle hinzu?

Öffne **Eden.exe** oder starte unter Linux `sh start-linux.sh`. Wähle auf der Startseite unter **„Wer denkt für die Bewohner?“** das Standardmodell für dein Dorf.

| Du möchtest … | So geht es |
| --- | --- |
| Ollama nutzen | Lade zum Beispiel mit `ollama pull qwen3:8b` ein Modell. Wähle **Auf diesem PC → Erneut suchen** und dann das Modell aus der Liste. |
| LM Studio nutzen | Lade ein Modell in LM Studio und starte dort den lokalen Server. Wähle in Eden **Auf diesem PC → Erneut suchen** und das geladene Modell. |
| OpenRouter nutzen | Erstelle einen [API-Schlüssel](https://openrouter.ai/keys). Wähle **Über das Internet**, füge ihn unter **Schlüssel** ein und trage unter **Modell** die Modell-ID aus dem [Katalog](https://openrouter.ai/models) ein. Setze ein positives Monatslimit in US-Dollar. **0 deaktiviert das Monatslimit.** |

Klicke auf **Modell testen**. Bei Erfolg kannst du ein Rückfallmodell wählen, das Tempo einstellen und **Welt starten** anklicken. Auch der Test kann bei einem externen Anbieter Geld kosten.

**Verschiedene Modelle im selben Dorf** kannst du in der **2D-Ansicht** einstellen. Wähle einen Bewohner, öffne **Sprachmodell**, trage zum Beispiel `lokal:qwen3:8b` ein und klicke auf **Übernehmen**. Leere das Feld und bestätige erneut, um zum Dorfstandard zurückzukehren.

[Ausführliche Anleitung mit Beispielen für OpenRouter, eigene Server, Claude und ChatGPT über Codex](docs/modelle-einbinden.md)

## Aufbau

| Ordner | Inhalt |
| --- | --- |
| `eden/simulation/` | Simulationskern: Weltregeln, Bewohner, Gesellschaft, Bauen, Generationen |
| `eden/gateway/` | Anbindung der Sprachmodelle (ab Phase 4) |
| `eden/server/` | Schnittstelle für Web-Oberfläche und Godot (ab Phase 3) |
| `eden/server/web/` | 2D-Oberfläche im Browser (HTML/JS/Canvas, kein Build-Schritt), unter `/2d` |
| `eden/server/web3d/` | 3D-Ansicht im Browser – Godot-Web-Export, nicht eingecheckt: `eden ansicht holen` ([Anleitung](docs/ansicht-3d.md)) |
| `godot/` | 3D-Ansicht (ab Phase 5) |
| `blender/` | Quelldateien des Gebäude-Baukastens (ab Phase 7) |
| `experiments/` | Experimente zum Nachspielen |
| `docs/` | Entscheidungen und Phasenplan |

Grundsatz: Der Simulationskern ist die einzige Wahrheit über die Welt. Oberfläche und Godot
zeigen nur an, Sprachmodelle schlagen nur vor – die Weltregeln entscheiden.

## Loslegen

Voraussetzung: Python 3.11 oder neuer (Linux, Windows, macOS).
Ausführliche Anleitung für Windows inkl. Blender und Godot: [docs/einrichtung-windows.md](docs/einrichtung-windows.md).
Sprachmodelle einbinden (ohne KI, lokal mit Ollama/LM Studio, OpenRouter, Rückfallmodell): [docs/modelle-einbinden.md](docs/modelle-einbinden.md).
Dauerbetrieb als Dienst im Proxmox-Container: [docs/betrieb-proxmox.md](docs/betrieb-proxmox.md).
Selbst betreiben – auf dem eigenen Linux-Rechner oder einem gemieteten Server: [docs/betrieb-selbst.md](docs/betrieb-selbst.md).
Schnittstelle für Anzeigen wie Godot: [docs/schnittstelle.md](docs/schnittstelle.md).

```bash
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows (PowerShell):
.venv\Scripts\Activate.ps1

pip install -e ".[dev,server]"   # ohne Server reicht: pip install -e ".[dev]"
pytest           # Tests (der Browser-Abnahmetest braucht zusätzlich:
                 #   pip install -e ".[browser]" && playwright install chromium)
```

## Am einfachsten: die Startseite

```bash
eden start
```

Öffnet den Browser mit der Startseite: neue Welt anlegen (Name, Bewohnerzahl, Startwert) oder eine
vorhandene fortsetzen, wählen, wer für die Bewohner denkt (ohne KI, ein lokales Modell oder
OpenRouter – mit Test-Knopf), ein Rückfallmodell und das Tempo – dann „Welt starten“. Die
Einstellungsdateien schreibt die Startseite selbst. Zurück zur Startseite: `/start/`.

## Bedienung über die Kommandozeile

```bash
eden neu                      # neue Welt erschaffen (Einstellungen aus config.toml)
eden neu --startwert 42 --bewohner 12 --ueberschreiben
eden lauf --tage 30           # auch --stunden, --jahre; Strg+C hält sauber an und speichert
eden status                   # Zeit, Bewohnerzahl, Alter
eden bewohner                 # alle Bewohner
eden bewohner 6               # Einzelheiten zu Bewohner 6
eden karte                    # Karte mit Orten und Bewohnern
eden protokoll --letzte 20    # Ereignisse; auch --art geburtstag, --bewohner 6

# KI-Bewohner: in config.local.toml einschalten, z. B.
#   [ki]
#   standard = "openrouter:qwen/qwen3.7-flash"   # "regeln" = aus, "test" = Test-Modell ohne Kosten
#   [anbieter.openrouter]
#   schluessel = "sk-or-…"
# Sprachmodelle (Anbieter und Schlüssel in config.local.toml, siehe config.example.toml)
eden ki status                # Anbieter, Budget, bisherige Anfragen
eden ki test "Wie war dein Tag?" --modell openrouter:qwen/qwen3.7-flash

# Nachspielen: aufgezeichneten Lauf ohne KI-Kosten in einer Kopie wiederholen
# (gleicher Programmstand nötig; die Kopie kann danach normal weiterlaufen – „Was wäre, wenn …“)
eden nachspielen --ziel kopie.db                 # ganz, mit Vergleich am Ende
eden nachspielen --ziel kopie.db --bis-tag 30    # nur bis Tag 30

# God Mode: eingreifen (wird mit allen Werten protokolliert)
eden eingriff duerre --tage 60 --staerke 0.7
eden eingriff regen
eden eingriff seuche --anteil 0.5
eden eingriff vorrat --nahrung 1000 --holz -200
```

### Als Server (dauerhaft, Steuerung über Browser/API)

```bash
eden ansicht holen            # einmalig und nach Updates: 3D-Ansicht für den Browser (ohne Godot)
eden server                   # Browser: http://localhost:8000 (3D) · /2d (leicht) · API-Doku: /docs
eden server --tempo 10        # 10 simulierte Stunden pro Sekunde (0 = so schnell wie möglich)
eden server --host 0.0.0.0    # im ganzen Netz erreichbar
```

**Steuern und Eingreifen im Browser** (Pause, Tempo, God Mode) ist geschützt: Läuft der Server
nur lokal (Standard), geht es ohne Schlüssel. Mit `--host 0.0.0.0` braucht es einen
**Zugangsschlüssel** – entweder fest in `config.local.toml` (`[server] schluessel = "…"`) oder
beim Start automatisch erzeugt und angezeigt. Vom Server-Rechner selbst geht es ohne Schlüssel;
`--schluessel-pflicht` verlangt ihn überall (z. B. hinter einem Reverse Proxy). Zuschauen ist frei.

Tastatur im Browser: Leertaste = Pause/Weiter, Esc = Auswahl aufheben.

Solange der Server läuft, ist die Welt für schreibende Befehle (`lauf`, `eingriff`, `neu`)
gesperrt – gesteuert wird dann über den Server. Lesende Befehle funktionieren weiter.

Jeder Befehl nimmt `--datei pfad/zur/welt.db`, um mit mehreren Welten zu arbeiten.

Eigene Einstellungen: `config.example.toml` nach `config.toml` kopieren. Private Werte
(API-Schlüssel) gehören in `config.local.toml` – diese Datei wird nie eingecheckt.

## Lizenz

MIT, siehe [LICENSE](LICENSE).
