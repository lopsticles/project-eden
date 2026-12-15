# Einrichtung auf dem Windows-Entwicklungsrechner

Ziel: PROJECT EDEN lokal entwickeln und testen, dazu Blender und Godot für die 3D-Welt.
Der Dauerbetrieb läuft später auf dem Proxmox-Host – hier geht es nur ums Entwickeln.

Der Code läuft unter Windows: Die automatischen Tests auf GitHub prüfen bei jedem Hochladen
auch Windows mit Python 3.11 und 3.12.

## 1. Werkzeuge installieren

| Werkzeug | Hinweis |
| --- | --- |
| [Git für Windows](https://git-scm.com/download/win) | Bei „Configuring the line ending conversions“: **Checkout as-is, commit Unix-style line endings** |
| [Python 3.12](https://www.python.org/downloads/windows/) | Häkchen **„Add python.exe to PATH“** setzen |
| [VS Code](https://code.visualstudio.com/) (optional) | mit der Python-Erweiterung von Microsoft |

## 2. Projekt holen und starten

Entpacke das Beta-Paket. Im entpackten Projektordner in PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev,server]"
.venv\Scripts\python -m pytest   # alle Tests sollten bestehen
.venv\Scripts\eden neu
.venv\Scripts\eden server --tempo 5
```

Dann im Browser **http://localhost:8000** öffnen. Fragt die Windows-Firewall nach,
genügt „Private Netzwerke“.

Später aktualisieren:

```powershell
# Nach Sicherung und Entpacken der neuen Version
.venv\Scripts\python -m pip install -e ".[dev,server]"   # falls neue Pakete dazugekommen sind
```

Hinweis: Welten aus älteren Versionen lassen sich nach Änderungen am Datenformat nicht mehr
laden – `eden neu --ueberschreiben` legt dann eine neue an.

## 3. 3D-Werkzeuge (für Phase 5 und 7)

1. **Intel-Grafiktreiber aktualisieren** (Intel Arc B580) – wichtig für Blender und Godot.
2. **[Blender](https://www.blender.org/download/)** (aktuelle Version):
   *Bearbeiten → Einstellungen → System → Cycles Render Devices → oneAPI* und die B580 auswählen.
3. **[Godot 4](https://godotengine.org/download/windows/)** – die **Standard-Version, nicht .NET**.
   ZIP entpacken, fertig (keine Installation nötig; nutzt Vulkan).

## 4. Erste Ideen zum Ausprobieren

- **Stiltest in Blender:** eine einzige Hütte im Stil des Zielbilds (Strohdach, Fachwerk, warme
  Farben), aus Bauteilen zusammengesetzt (Wand, Dach, Tür, Fenster, Schornstein). Als **GLB**
  exportieren und in Godot öffnen – so zeigt sich früh, ob der Look in Echtzeit trägt.
  Das ist der Keim des modularen Baukastens (siehe Gesamtplan, „Grafik und Design“).
  **Erste Version vorhanden** (Zielbild: [zielbild.png](zielbild.png)):
  `blender/stiltest/stiltest_huette.py` baut die Hütte aus Bauteilen und exportiert
  `godot/modelle/stiltest/huette.glb` und `baukasten.glb`. Neu erzeugen:
  `blender --background --python blender/stiltest/stiltest_huette.py`.
  Ansehen: in Godot die Szene `stiltest/stiltest.tscn` öffnen und mit F6 starten (Maus ziehen =
  drehen, Mausrad = zoomen, Leertaste = automatisch drehen). Weitere Skripte: Bäume
  `blender/natur/baeume.py`, Bewohner `blender/figuren/figuren.py` (gleicher Aufruf).
- **Freie Modell-Pakete sichten:** z. B. auf [kenney.nl](https://kenney.nl/assets) und
  [quaternius.com](https://quaternius.com/) (mittelalterliche Gebäude, Natur, Figuren).
  Nur Pakete mit Lizenz **CC0** verwenden – das passt zur späteren Open-Source-Veröffentlichung.
  Herkunft und Lizenz jedes Pakets notieren.

## 5. 3D-Ansicht der laufenden Welt (Godot)

`godot/welt/` zeigt die laufende Simulation über die [Schnittstelle](schnittstelle.md):
Gelände und Orte aus `GET /api/karte`, Bewohner live über den WebSocket `/api/live`,
Tageslicht nach der Simulationsstunde, Leisten mit Zeit, Vorräten, Ereignissen und dem
ausgewählten Bewohner (mit Vorhaben, Gedanke und Habe); Felder wachsen auf ihrer `flaeche`.
Sprechblasen: was gerade gesagt wird (`bewohner[].rede`), sonst „…“ beim Reden; ältere Server ohne
`rede` zeigen den Wortwechsel aus dem Ereignis `gespraech` (unfreundlicher Eindruck mit rotem Rand
und „!“). Phase 6: Versammlungen stehen im Kreis um ihren Ort, Reden mit blauem Rand (live aus
`GET /api/regeln`), Ergebnis als ✓/✗; Geben, Nehmen, Tausch als aufsteigende Zeichen („+3 Holz“,
heimlich in Violett); rechts unter den Ereignissen die geltenden Dorfregeln und angekündigte
Versammlungen. Ortsnamen erscheinen nur in der Übersicht (ab etwa 26–40 m Kameraabstand), aus der
Nähe würden sie Gebäude verdecken. Überlappende Blasen weichen nach oben aus, nahe Bewohner haben Vorrang.
Aussehen in Richtung [Zielbild](zielbild.png): `welt/boden.gdshader` malt den Boden (Wiesenflecken,
ausgefranste Wege und Plätze, Ackerfurchen), Felder haben Holzzäune mit einem Tor zum Dorfplatz, auf der
Wiese stehen Blumeninseln, Buschgruppen und einzelne Bäume. Wo ein Gebäude entsteht oder ein Ort liegt,
weichen Pflanzen, Waldbäume und Felsen. Am Desktop gibt es Tiefenunschärfe wie bei einem Miniaturfoto
(im Browser nicht).
Dichtes, im Wind wogendes Gras wächst nur im Umkreis der Kamera (`welt/gras.gd`, ein MultiMesh): `--gras=0.5`
halbiert es, `--gras=0` schaltet es ab (Standard 1, im Browser 0,25). Zum Messen der Leistung:
`--bildrate=0` hebt die Bremse auf 30 Bilder/s auf, das Bildschirmfoto nennt dann Bilder/s und GPU-Zeit.
Gespräche gibt es nur mit einem Sprachmodell – ohne (`standard = "regeln"`) reden die Bewohner
nicht. Zum Ausprobieren ohne Schlüssel reicht in der **nicht eingecheckten** `config.local.toml`:
`[ki]` `standard = "test"` (feste Testsätze).

1. Server starten (siehe oben): `eden server --tempo 5`
2. Godot starten, Ordner `godot/` importieren und mit F5 ausführen (Hauptszene `welt/welt.tscn`).

| Bedienung | |
| --- | --- |
| Linksklick auf einen Bewohner | auswählen (Ring, Profil links); Esc oder × hebt die Auswahl auf |
| Tab, Klick auf „☰ Bewohner“ oben | Bewohnerliste (sortierbar); Klick auf einen Namen wählt aus und fährt die Kamera hin |
| „Mehr“ im Profil | alles wie in der 2D-Ansicht: Denken, Meinungen, Familie, Fertigkeiten, Persönlichkeit, Sprachmodell ändern, eigene Ereignisse |
| W/A/S/D oder Pfeiltasten | Kamera verschieben |
| Q/E, rechte Maustaste ziehen | drehen und neigen |
| mittlere Maustaste ziehen | verschieben |
| Mausrad | zoomen |
| Leertaste, Leiste unten links | Pause/Weiter, Tempo −/+, Zugangsschlüssel, „2D“ öffnet die 2D-Ansicht im Browser |
| God Mode unten rechts | Trockenheit, Regen, Krankheit, neue Ressourcen (wie in der 2D-Ansicht) |

Läuft der Server auf einem anderen Rechner, die Adresse nach `--` übergeben:
`Godot_v4.7.2-stable_win64.exe --path godot -- --server=192.168.1.20:8000`.
Für Bildschirmfotos ohne Bedienung (z. B. zum Prüfen):
`… -- --bildschirmfoto=C:/pfad/bild.png --warten=3 --mitte=21,36 --abstand=30 --auswahl=6`
(`--mitte` in Kartenfeldern). Fehlt der Ansicht etwas an der Schnittstelle, steht es in
[wuensche-schnittstelle.md](wuensche-schnittstelle.md).

## 6. Gebäude-Baukasten (Phase 7)

`blender/baukasten/baukasten.py` erzeugt die Bauteile im Raster der Karte (ein Wandteil = 1 Feld
= 2,5 m; Formen aus dem Stiltest) als `godot/modelle/baukasten/baukasten.glb`:

```powershell
& "C:\Users\post\Desktop\blender-4.5.9-windows-x64\blender.exe" --background --python blender/baukasten/baukasten.py
```

`godot/gemeinsam/gebaeude.gd` setzt daraus jedes Gebäude aus Art, Grundfläche, Türseite und
Baufortschritt zusammen; die Live-Ansicht nutzt es für das Lager (Scheune 2×2, daneben je nach
Bestand bis zu vier Holzstapel und Steinhaufen – je ein Drittel der Lagerziele der Simulation,
vier heißt „Ziel erreicht“) und für Orte mit `flaeche` (Vorschlag in
[wuensche-schnittstelle.md](wuensche-schnittstelle.md)). Alle Arten, Größen, Türseiten und
Baustufen nebeneinander: `Godot_v4.7.2-stable_win64.exe --path godot res://baukasten/baukasten.tscn`
(rechte Maustaste drehen, Mausrad zoomen; `-- --bildschirmfoto=…` wie oben).

## Noch nicht nötig

- **Ollama / Sprachmodelle:** kommen auf den Proxmox-Host mit der RTX 3060. Zum Testen in
  Phase 4 reicht vom Windows-Rechner aus OpenRouter oder der Zugriff auf den Host im Netz.
