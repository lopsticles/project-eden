# Freie Modell-Pakete – Sichtung

Stand: 27.11.2026. Ziel: Pakete für das Dorf im Stil des [Zielbilds](zielbild.png), passend zur
späteren Open-Source-Veröffentlichung (MIT). Regel aus der
[Einrichtungsanleitung](einrichtung-windows.md): **nur CC0**, Herkunft und Lizenz jedes Pakets
notieren (Tabelle „Verwendet“ unten).

## Ergebnis in Kürze

- **Kenney:** Jede Paketseite nennt ausdrücklich *Creative Commons CC0*. → unbedenklich, auch im
  öffentlichen Repo.
- **Quaternius:** Die Paketseiten nennen „CC0“, die Website führt aber seit 28.08.2026 eine eigene
  **„Quaternius Asset License (QAL) v1.0“**: kostenlos, ohne Namensnennung, auch kommerziell –
  aber **keine Weitergabe der Modelle als Modelle** („as a standalone asset, asset pack, stock file,
  template, or similar product“). Laut QAL gilt die Fassung, die beim Herunterladen galt.
  → Ein fertiges Spiel mit diesen Modellen ist erlaubt. Die rohen Dateien in einem **öffentlichen**
  Repo sind ein Graubereich, und Weitergabe könnte darunter fallen. Vor Verwendung klären, sonst
  nur Kenney und eigene Modelle verwenden.
- Stilistisch kommt **Quaternius** dem Zielbild näher (texturierte, „Ghibli“-artige Natur,
  modulares mittelalterliches Dorf). **Kenney** ist flacher und einfarbiger.
- Ein fertiges Fachwerk-mit-Strohdach-Set gibt es bei beiden nicht genau im Stil des Zielbilds.
  Die Häuser bleiben deshalb Sache des eigenen Baukastens (`blender/stiltest/`), und die Pakete
  liefern vor allem **Natur, Requisiten und Figuren**.

## Kenney (kenney.nl) – CC0

Formate stehen nicht auf den Seiten. Kenney liefert erfahrungsgemäß GLB/glTF, FBX und OBJ;
nach dem Herunterladen prüfen. Der Download läuft über den Knopf auf der Seite (Spende optional).

| Paket | Modelle | Inhalt | Eignung |
| --- | --- | --- | --- |
| [Fantasy Town Kit](https://kenney.nl/assets/fantasy-town-kit) | 160 | mittelalterliche Häuser, Mauern, Stadt (v2.0, neu gemacht) | Ideen für Bauteile, Requisiten |
| [Nature Kit](https://kenney.nl/assets/nature-kit) | 330 | Bäume, Felsen, Pflanzen | **Natur – erster Kandidat** |
| [Survival Kit](https://kenney.nl/assets/survival-kit) | 80 | Werkzeuge, Lager, Natur (v2.0) | Werkzeuge, Holz/Stein-Lager |
| [Mini Characters](https://kenney.nl/assets/mini-characters) | 40 | kleine Figuren mit Animationen | Platzhalter-Bewohner |
| [Blocky Characters](https://kenney.nl/assets/blocky-characters) | 20 | Klötzchen-Figuren mit Animationen | eher nicht (Stil) |
| [Mini Shop](https://kenney.nl/assets/mini-shop) | 30 | Laden (eher modern) | eher nicht |

Noch nicht angesehen: Castle Kit, Retro Fantasy Kit, Graveyard Kit (Friedhof → Gräber),
Furniture Kit, Food Kit, Mini Forest, Animated Characters (Survivors/Retro).

## Quaternius (quaternius.com) – CC0 laut Paketseite, QAL siehe oben

| Paket | Modelle | Formate | Inhalt | Eignung |
| --- | --- | --- | --- | --- |
| [Medieval Village MegaKit](https://quaternius.com/packs/medievalvillagemegakit.html) | 304 | FBX, OBJ, Blend, glTF | modulare Wände, Dächer, Türen, Fenster, Ranken, rasterfest (2025); Teil frei, Pro/Source kostenpflichtig | **Vergleich für unseren Baukasten** |
| [Medieval Village Pack](https://quaternius.com/packs/medievalvillage.html) | 44 | FBX, OBJ, Blend | Häuser und Requisiten (2020) | Requisiten |
| [Stylized Nature MegaKit](https://quaternius.com/packs/stylizednaturemegakit.html) | 116 | FBX, OBJ, Blend, glTF | 40 Bäume, 35 Pflanzen/Blumen, 27 Felsen, Gras, Büsche, texturiert (2024) | **Natur – stilistisch am nächsten am Zielbild** |
| [Ultimate Stylized Nature](https://quaternius.com/packs/ultimatestylizednature.html) | 63 | FBX, OBJ, Blend, glTF | Natur mit nahtlosen Texturen und Normalmaps | Natur |
| [Ultimate Crops Pack](https://quaternius.com/packs/ultimatecrops.html) | 102 | FBX, OBJ, Blend | Feldfrüchte in 5 Wachstumsstufen, untexturiert | **Felder je Jahreszeit** (passt zur Simulation) |
| [Universal Base Characters](https://quaternius.com/packs/universalbasecharacters.html) | 26 | FBX, glTF | 6 Grundfiguren mit Rig, 20 Frisuren (2025) | **Bewohner** |
| [Universal Animation Library](https://quaternius.com/packs/universalanimationlibrary.html) | 120+ Anim. | FBX, GLB, Blend | Gehen, Sitzen, Tod, Gesten …, übertragbar | **Bewohner-Animationen** |
| [Farm Animal Pack](https://quaternius.com/packs/farmanimal.html) | 7 | FBX, OBJ, Blend | Nutztiere mit Animationen, untexturiert | später (Tiere) |

## Empfehlung

1. ~~*Kenney Nature Kit* in den Stiltest stellen~~ – erledigt (27.11.2026). Befund: Die
   Originalfarben (Mint/Lachs) passen nicht zum Zielbild. Nach dem Umfärben beim Laden, nach
   Materialnamen (`godot/stiltest/stiltest.gd`, `PALETTE`), passt es gut. Die kantigen Baumformen
   bleiben aber deutlich gröber als die runden Kronen im Zielbild – für Bäume später Quaternius
   oder eigene Modelle prüfen.
2. **Klären:** Ob Quaternius-Modelle ins öffentliche Repo dürfen (QAL §3a). Bis dahin
   Quaternius-Dateien **nicht einchecken**, sondern nur lokal ausprobieren (z. B. unter
   `godot/fremd/`, per `.gitignore` ausgeschlossen).
3. Häuser weiter selbst bauen. Das Medieval Village MegaKit dient nur als Vorbild für Raster und
   Bauteile.

## Verwendet

Jedes Paket, das ins Repo kommt, hier eintragen.

| Paket | Quelle | Lizenz | Version/Datum geladen | Ablage im Repo |
| --- | --- | --- | --- | --- |
| Kenney Nature Kit 2.1 (329 Modelle, GLB) | [kenney.nl/assets/nature-kit](https://kenney.nl/assets/nature-kit) | CC0 (`License.txt` liegt bei) | 27.11.2026 | `godot/modelle/kenney_nature-kit/` |
| Eigene Modelle: Figuren, Bäume und Büsche, Baukasten, Stiltest (GLB, Strohtextur im Skript erzeugt) | selbst gebaut mit den Skripten in `blender/figuren/`, `blender/natur/`, `blender/baukasten/`, `blender/stiltest/` | MIT wie der Code | ab 27.11.2026 | `godot/modelle/figuren/`, `natur/`, `baukasten/`, `stiltest/` |
| Oberflächen-Strukturen (11 Graustufen-Kacheln: leinen, wolle, leder, stroh, holz, stein, rinde, putz, filz, seil, eisen) | mit Google Gemini erzeugt (Prompts von Claude), danach nahtlos gemacht, in Graustufen umgerechnet und auf mittlere Helligkeit 0,82 gebracht | KI-erzeugt, kein Urheberrecht beansprucht; nach den Gemini-Bedingungen frei nutzbar | 06.–07.12.2026 | `godot/texturen/` (Rohbilder nur lokal in `texturen_roh/`, nicht im Repo) |
