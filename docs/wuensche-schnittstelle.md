# Wünsche an die Schnittstelle (aus der 3D-Ansicht)

Was der Godot-Ansicht (`godot/welt/`) an [docs/schnittstelle.md](schnittstelle.md) fehlt oder
helfen würde. Nichts davon blockiert die Ansicht – es gibt jeweils eine Notlösung.
Neueste oben.

> **Wunsch an die Ansicht (07.12.2026, Linux):** Auf dem Linux-Rechner lag eine nicht committete
> Änderung an `oberflaeche.gd`, die die **Dorfregeln unter den Ereignissen einklappt**: eingeklappt
> nur eine Zeile „▸ Dorfregeln: 13 · ◆ Versammlung“, Klick klappt auf, aufgeklappt höchstens 14
> Zeilen (`max_lines_visible`) – viele lange Regeln verdeckten sonst das halbe Bild. Sie passte nicht
> mehr auf den Umbau (Regeln jetzt in `reiter.gd`, `_regeln_kurz`) und wurde verworfen. Falls noch
> gewünscht, bitte dort neu bauen, ähnlich wie `_alte_regeln_offen` im Reiter Gesellschaft.
>
> **Umgesetzt (07.12.2026, Windows):** in `reiter.gd` (`_regeln_kurz_fuellen`). Eingeklappt (Standard)
> eine Zeile „▸ Dorfregeln: 13 · ◆ Versammlung“, Klick klappt auf; aufgeklappt stehen angekündigte
> Versammlungen zuerst, dann die Regeln, höchstens 14 Zeilen, darunter bei Bedarf „… alle Regeln unter
> Gesellschaft“ (Klick öffnet den Reiter). Der Zustand bleibt in `user://bedienung.cfg`
> (`[reiter] regeln_offen`).

> **Umgesetzt in der Ansicht (29.11.2026, Windows, Phase 8):** Kinder werden nach `alter` kleiner gezeichnet
> (Größe nach Wachstumskurve, Kopf verhältnismäßig größer), unter 14 mit eigenen Kindermodellen (zwei
> Mädchen, zwei Jungen), Frauen ab 55 mit dem Modell `alte`; wer 14 oder alt wird, wechselt das Modell an
> Ort und Stelle. Kleinkinder (unter 6) stehen beim Spielen seitlich vor Mutter oder Vater (Geschwister
> abwechselnd links/rechts), rennen dort im kleinen Kreis und rudern mit den Armen; schlafen liegen sie
> parallel daneben und sind mit drinnen, wenn die Eltern im Haus schlafen. `schwanger` zeigt einen Bauch.
> Zeichen über dem Kopf: `partnerschaft` (♥ / abgewiesen / getrennt), `schwanger`, `geburt` („+1 Kind“).
> Im Profil: Kleinkind/Kind, Partner, Kinder mit Alter, Eltern, „schwanger seit …“ und die drei besten
> Fertigkeiten – aus `GET /api/bewohner/{id}`, alle 3 s, solange jemand ausgewählt ist (sonst aus dem Takt).
> Nebenbei: Godot hing bei `--server=localhost:…` ab der zweiten HTTP-Anfrage im Verbindungsaufbau
> (zuerst IPv6 `::1`, `eden server` lauscht nur auf 127.0.0.1); die Ansicht nimmt jetzt selbst 127.0.0.1.

> **Erledigt (29.11.2026, Linux-Rechner):** Mehr Abstand zu Lager und Lagerfeuer – um beide bleiben jetzt
> 5×5 statt 3×3 Felder unbebaut (gilt für neue Bauten). `schlafplatz` steht jetzt auch in
> `/api/bewohner`. Die Web-Ansicht zeigt die Gebäude ebenfalls; damit ist 7.4 fertig.

> **Umgesetzt in der Ansicht (28.11.2026, Windows, Phase 7.4 3D-Teil):** Gebäude aus Karte und `bauten`
> (auch `hütte`; wechseln Art, Fläche oder Tür, wird neu aufgestellt), Schild mit „im Bau 40 %“ bzw.
> „verschlossen“, Scheunen-`vorrat` als Holzstapel, Steinhaufen und Säcke, Werkbank und Amboss an der
> Werkstatt; Tätigkeiten `bauen`, `werkzeug` (mit Werkzeug in der Hand), `einbrechen`; wer im Gebäude
> schläft, ist unsichtbar (drinnen), und nachts leuchtet es warm an der Tür; Stapel am Lager verschwinden,
> wo ein Gebäude steht; im Profil „an/in <Gebäude>“ und `schlafplatz`; `werkzeug` in Habe
> und Lager.

> **Erledigt (28.11.2026, Linux-Rechner, 3):** Gebäude nach dem Vorschlag unten (Phase 7.1): `flaeche`,
> `tuer`, `fortschritt`, dazu `besitzer`, `verschlossen` am Ort in `/api/karte`; `bauten` im Takt
> enthält **immer alle** Gebäude vollständig. Arten: `hütte` (mit ü), `haus`, `scheune`, `unterstand`,
> `werkstatt`. Gebaut wird erst mit 7.2 – bis dahin gibt es noch keine Gebäude in laufenden Welten.

> **Erledigt (28.11.2026, Linux-Rechner, 2):** `GET /api/regeln` liefert bei `reden[]` jetzt auch die
> Bewohner-`id` (`{"id", "name", "text"}`). Das Abfragen alle 2 s bleibt vorerst nötig.

> **Erledigt (28.11.2026, Linux-Rechner):** `bewohner[].rede` im Live-Bild und `orte[].flaeche`
> (Zellen je Feld) in `/api/karte` – siehe schnittstelle.md. Offen: Gebäude-Grundfläche (kommt mit
> Phase 7) und `platz` am Ort (die Verteilung in der Anzeige reicht vorerst).

> **Umgesetzt in der Ansicht (28.11.2026, Windows):** `rede`, `flaeche`, `habe/vorhaben`,
> Tätigkeiten `tauschen`/`versammlung`, Ereignisse aus 6.2/6.3 und `GET /api/regeln`.

## Vorschlag für Gebäude (Phase 7) – so liest die Ansicht sie schon

Der Baukasten (`blender/baukasten/`, `godot/gemeinsam/gebaeude.gd`) setzt jedes Gebäude aus
wenigen Angaben zusammen – welche Arten es gibt, wer was wo baut und was es kostet, entscheidet
der Kern. Die Ansicht versteht derzeit (alles optional, unbekannte Felder werden ignoriert):

- In `GET /api/karte`: ein Ort mit beliebiger `art` und **`flaeche`** `{"x", "y", "breite", "hoehe"}`
  (wie bei Feldern, Kartenfelder; `zellen` darf fehlen) wird als Gebäude gezeigt, dazu
  **`tuer`**: `"n" | "o" | "s" | "w"` (fehlt sie: Tür zum Dorfplatz) und **`fortschritt`** 0…1
  (fehlt er: fertig).
- Im Takt: **`bauten`** `{"<ort_id>": {"fortschritt": 0.4}}` für Gebäude, an denen sich etwas
  geändert hat. Ist die ID neu, genügt derselbe Eintrag mit `art`, `name`, `flaeche`, `tuer` –
  dann entsteht das Gebäude ohne neues Laden der Karte.
- Arten mit eigenem Aussehen: `haus` (auch `huette`, `werkstatt`, `schmiede`), `scheune` (auch
  `lager`, `speicher`, `stall` – Tor, keine Fenster), `unterstand` (auch `schuppen`). Alles andere
  sieht aus wie ein Haus. Größen 1–4 × 1–3 Felder passen genau, größere werden gestreckt.
- Baustufen nach `fortschritt`: Sockel bis 0,15 · Fachwerk bis 0,45 · Putz bis 0,7 · Giebel 0,75 ·
  Dach 0,85 · Schornstein 0,95; unter 1 liegen Balken und Steine daneben.

| Datum | Wunsch | Warum | Notlösung derzeit |
| --- | --- | --- | --- |
| 02.12.2026 | **Erledigt (02.12.2026, Proxmox):** `main()` ersetzt nicht darstellbare Zeichen jetzt (`reconfigure(errors="replace")`), offen bleibt nur der `pip install`-Fall. **Auch erledigt (02.12.2026, Windows):** `eden ansicht holen` endet jetzt ohne Fehler („→“ wird „?“); `pip install -e ".[browser]"` lief auf demselben PC (Stand 1b6508a) sauber durch – der Fehler ließ sich nicht mehr nachstellen, Ursache unbekannt. – **`eden` auf der Windows-Konsole: Ausgabe mit „→“ bricht ab.** `eden ansicht holen` lädt den Export vollständig, stirbt dann aber bei `print(f"3D-Ansicht geholt ({stand}) → …")` (`eden/__main__.py:431`) mit `UnicodeEncodeError: 'charmap' codec can't encode character '→'` – die Konsole nutzt cp1252. Betrifft auch `eden lauf` (Zeile 106), `eden bewohner` (210), `eden nachspielen` (471). Vorschlag: in `main()` einmal `sys.stdout.reconfigure(errors="replace")` (oder `encoding="utf-8"`), dasselbe für `stderr`. Ähnlich: `pip install -e ".[browser]"` scheiterte beim Bauen des Pakets an einem „→“ (Windows, Python 3.12) | Auf dem Windows-PC sieht ein erfolgreiches Holen wie ein Absturz aus (Fehlercode, Traceback) | `PYTHONIOENCODING=utf-8` setzen oder die Fehlermeldung ignorieren – die Dateien in `eden/server/web3d/` sind da. |
| 28.11.2026 | **Gebäude** wie im Vorschlag oben: `flaeche`, `tuer`, `fortschritt` am Ort, `bauten` im Takt (ersetzt den Wunsch „Grundfläche und Ausrichtung“ vom 27.11.) | Bauen sichtbar machen, auch halbfertig, ohne die Karte neu zu laden | Noch nichts nötig – es gibt noch keine Gebäude. |
| 28.11.2026 | **Reden auf Versammlungen im Live-Bild**, z. B. `bewohner[].rede` auch während `taetigkeit: "versammlung"` (mit `mit: null`), oder in `GET /api/regeln` bei `reden[]` zusätzlich die Bewohner-`id` | Die Ansicht muss sonst alle 2 s `/api/regeln` abfragen und Reden über den **Namen** dem Bewohner zuordnen – bei gleichen Namen geht das schief | Abfrage alle 2 s, solange jemand `versammlung` hat. **Teilweise erledigt:** `reden[].id` kommt und wird genutzt (`sprechblasen.gd`, `versammlungen`); offen bleibt nur `rede` im Live-Bild statt Abfragen. |
| 27.11.2026 | **Gesagtes am Bewohner, solange er redet**, z. B. `bewohner[].rede: {"mit": 7, "text": "…"}` während `taetigkeit: "reden"` | Das Ereignis `gespraech` kommt erst, wenn beide Antworten da sind – dann gehen die zwei oft schon wieder auseinander, die Sprechblasen erscheinen zu spät | Beim Reden eine „…“-Blase; der Wortwechsel aus dem Ereignis wird nachträglich gezeigt (`godot/welt/sprechblasen.gd`). |
| 27.11.2026 | **Zellen eines Feldes** in `GET /api/karte`, z. B. `orte[art=feld].zellen: [[x, y], …]` oder ein Rechteck `{x, y, breite, hoehe}` | `felder[id]` (Aussaat, Ertrag) soll auf genau den Zellen wachsen, die zu diesem Feld gehören | Jede `"`-Zelle wird dem **nächstgelegenen** Feld-Ort zugeordnet (`gelaende.gd`, `_felder`). Das klappt, solange die Felder getrennt liegen. |
| 27.11.2026 | Optional: **Platz am Ort** je Bewohner, z. B. `platz: 0…n` (Reihenfolge der Ankunft) | Am Lagerfeuer haben nachts alle exakt dieselbe Koordinate; die Anzeige verteilt sie selbst | Verteilung im Kreis nach Bewohner-ID (goldener Winkel), stabil, aber ohne Bezug zur Simulation. |

> **Neu für die 3D-Ansicht (29.11.2026, Phase 8):** Es gibt jetzt Kinder. Am Bewohner kommen `eltern`,
> `partner`, `schwanger`; Kleinkinder (unter 6) haben `taetigkeit` `spielen`/`schlafen` und stehen genau auf
> der Position von Mutter oder Vater – bitte daneben setzen und kleiner zeichnen (nach `alter`, unter 14).
> Neue Ereignisse: `partnerschaft`, `schwanger`, `geburt` (siehe schnittstelle.md).

## Beobachtung beim Testen (keine Schnittstellenfrage)

- 02.12.2026, CI (nur Doku geändert): `tests/test_rueckblick.py::test_abends_rueckblick_morgens_neues_ziel_im_plan`
  ist **wackelig** – zweimal an einem Tag auf `ubuntu-latest, 3.12`: Merge-Lauf 46883114634 zu PR #13 und
  Lauf 46921536835 zu PR #16, beide Male `assert plaene_tag2 and …` → `assert ([])` (Zeile 144), alle
  anderen Jobs grün; die nächsten Läufe auf `main` waren wieder grün, lokal (Windows) 3 von 3 grün.
  Vermutung: Der Test wartet nach `sim.laufen(22)` nur `time.sleep(0.05)` auf die Rückblicke im
  Hintergrund; auf einem langsamen CI-Rechner kommen dann am nächsten Morgen um 5 Uhr keine
  Tagesplan-Anfragen mit `tick == TAG + 5` zustande (oder sie fallen auf einen anderen Tick).
  Vorschlag: statt fester Pause auf die eingereichten Anfragen warten (wie bei `test_nachspiel`).

- ~~**28.11.2026, CI auf `main` rot seit a632376 (Phase 6.5):**~~ **Erledigt** in 34c7b8d (ruff ist jetzt auch auf dem
  Linux-Rechner eingerichtet und läuft vor jedem Push). ruff meldet in
  `experiments/abnahme-0.2/auswertung.py` Zeile 15–17 dreimal `RUF100` – die `# noqa: E402` sind
  überflüssig (E402 ist nicht eingeschaltet). Jeder Lauf bricht deshalb nach ~20 s ab, auch die
  PR-Läufe der 3D-Ansicht. Behebung: `ruff check --fix experiments/abnahme-0.2/auswertung.py`.
  Nicht von Windows aus geändert, weil die Datei zur Kern-Sitzung gehört.

> **Erledigt (28.11.2026, Linux-Rechner):** (1) `test_nachspiel` wackelte wirklich: Die Antworten im
> Test waren zufällig, und in etwa 1 von 15 Läufen kam kein Tausch zustande. Jetzt nimmt Ottilie
> Nahrung, solange sie keine hat, und bietet sonst Cedric (der stehen bleibt) einen Tausch an; Agnes
> ruft jeden Tag eine Versammlung ein. (2) „Keine Arbeit mit Test-Modell“ ist **kein Fehler im
> Rückfall**: Ein reines Regel-Dorf verhält sich an Tag 18–23 genauso (nur `frei`). Die Dorfregeln
> arbeiten nur bei Bedarf: Felder bestellt, Holz ≥ 2000, gesammelt wird erst unter 600 Portionen.
> Für Anzeige-Tests wählt das Test-Modell jetzt eine der heute möglichen Arbeiten (je Bewohner
> verschieden).

- 28.11.2026, CI zu PR #5 (nur Godot/Doku geändert): `tests/test_nachspiel.py::test_lauf_wird_exakt_nachgespielt`
  ist **wackelig** – im Push-Lauf 46134609290 auf `windows-latest, 3.11`
  `assert len({a[0] for a in original}) == 6` → `5 == 6` (eine der sechs Anfragearten fehlte;
  die übrigen Jobs wurden danach abgebrochen). Derselbe Commit lief im PR-Lauf 46134613806 komplett
  grün. Vermutlich hängt es von Zeit/Reihenfolge ab, ob z. B. ein Tausch oder eine Versammlung im
  kurzen Lauf zustande kommt.

- 28.11.2026, Stand `main` 7bf3863, neue Welt, `[ki] standard = "test"`: Über Tag 18–23 meldeten
  die Bewohner tagsüber nur `frei`, `reden`, `unterwegs`, `essen`, `trinken` – **keine einzige
  Arbeit** (kein `holzen`, `säen` …), die Nahrung im Lager sinkt stetig (3076 → 1815 bis Tag 95).
  Das Test-Modell plant `"tun": null` („das Dorf entscheidet“) – vermutlich fehlt dafür der
  Rückfall auf die Regel-Arbeit. Für Anzeige-Tests wäre Arbeit im Test-Modell hilfreich.

> **Erledigt (27.11.2026, Linux-Rechner):** Beide Beobachtungen unten waren *ein* Fehler: Ein
> Tagesplan ohne Feld `arbeit` galt als „nicht arbeiten“ statt „das Dorf entscheidet nach
> Regeln“ – das Test-Modell lässt das Feld weg. Behoben; außerdem antwortet das Test-Modell jetzt
> je Zweck mit festen Testsätzen (Gespräch: „Guten Tag! Wie läuft die Arbeit?“ – „Gut, danke der
> Nachfrage.“), also entstehen mit `standard = "test"` echte `gespraech`-Ereignisse ohne Kosten.
> Neu für die Anzeige: `bewohner[].gedanke` im Live-Bild (siehe schnittstelle.md).

- 27.11.2026, Stand `main` 2b3a30a, `[ki] standard = "test"`: Bewohner gehen auf `reden`, aber es
  entsteht **nie ein `gespraech`-Ereignis** – das Test-Modell antwortet nur
  `{"gedanke": …, "zweck": …}`, ohne `sagen`/`antwort`, und das Gespräch endet stumm
  (`gespraeche.py`, `fortsetzen`). Für Anzeige-Tests wären feste Testsätze im Test-Modell hilfreich.
- 27.11.2026, Stand `main` 73e5167, neue Welt (`eden neu --ueberschreiben`), ohne eingerichtetes
  Sprachmodell: Tagsüber melden **alle 20 Bewohner `taetigkeit: "frei"`** und bleiben am
  Lagerfeuer; nachts schlafen sie normal. Vor Phase 4.3 haben sie gearbeitet (holzen, säen …).
  Vermutlich fehlt ohne Modell der Rückfall auf den Regel-Tagesplan – bitte in Phase 4 prüfen.

> **Neu (02.12.2026, Linux): 3D-Ansicht im Browser.** Die Godot-Ansicht wird jetzt von GitHub Actions
> als Web-Export gebaut (`godot/export_presets.cfg`, Vorlage „Web“, Godot 4.7.2) und vom Server unter
> `/3d/` ausgeliefert; die 2D-Oberfläche liegt unter `/2d` ([ansicht-3d.md](ansicht-3d.md)).
> Für die Godot-Seite heißt das: `welt.gd` nimmt im Browser die Adresse der Seite als Server
> (`--server=` gilt weiter für den Editor/Desktop). Im Browser rendert Godot mit *Kompatibilität*
> (WebGL 2) – neue Shader und Effekte bitte auch mit diesem Renderer prüfen (Editor: oben rechts
> Renderer umstellen). `project.godot` importiert Texturen zusätzlich als ETC2/ASTC (Tablets);
> beim ersten Öffnen importiert der Editor deshalb einmal neu. Läuft die Ansicht im Browser nicht
> wie in der Desktop-Version, bitte hier eintragen.
> Nachtrag: `project.godot` hat jetzt `stretch/mode = "canvas_items"`; `welt.gd`
> (`_groesse_anpassen`) setzt die Stretch-Größe nach Pixeldichte × Schriftfaktor (Standard 1,25,
> `--schrift=`), mindestens 1400 Punkte breit. Neue Oberflächen-Elemente also in diesen Punkten
> planen; Positionen aus `unproject_position` passen weiterhin direkt.
