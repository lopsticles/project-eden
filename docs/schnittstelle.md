# Schnittstelle für Anzeigen (Godot, Browser, eigene Werkzeuge)

Der Simulationskern ist die einzige Wahrheit über die Welt. Anzeigen wie die 3D-Ansicht in
Godot **lesen** über diese Schnittstelle und **steuern** über dieselben Befehle wie der Browser.
Die vollständige, automatisch erzeugte Beschreibung mit allen Feldern steht unter
`http://<server>:8000/docs`.

**Zusage für Phase 4–5:** Änderungen an der Schnittstelle kommen nur *hinzu* (neue Felder,
neue Endpunkte). Bestehende Felder behalten Namen und Bedeutung. Ein Client sollte unbekannte
Felder einfach ignorieren.

## Server starten (zum Entwickeln auf dem Windows-PC)

```powershell
eden neu                       # einmal
eden server --tempo 5          # http://localhost:8000
```

Läuft der Server auf einem anderen Rechner: dort `eden server --host 0.0.0.0` und in Godot
dessen Adresse verwenden. Zuschauen braucht keinen Schlüssel.

## Ablauf für eine Anzeige

1. **Einmal:** `GET /api/karte` – Gelände und Orte aufbauen.
2. **Dauerhaft:** WebSocket `ws://<server>:8000/api/live` – zuerst eine Nachricht `"hallo"` mit
   dem vollständigen Bild, danach `"takt"`-Nachrichten bei jeder Änderung.
3. **Bei Bedarf:** `GET /api/bewohner/{id}` (Profil), `GET /api/protokoll`, `GET /api/statistik`.
4. Bricht die Verbindung ab: nach kurzer Pause neu verbinden (z. B. 0,5 s, dann verdoppeln bis 10 s).

## Koordinaten

- Die Karte ist ein Raster aus `breite` × `hoehe` Feldern (derzeit 64 × 64).
- **x nach rechts, y nach unten** (wie Bildschirmzeilen). In Godot 3D bietet sich an:
  `Vector3(x, hoehe_des_geländes, y)` – also Welt-y → Godot-z.
- 1 Einheit = 1 Feld. Feld `(fx, fy)` reicht von `fx` bis `fx+1`; seine Mitte ist `(fx+0.5, fy+0.5)`.
- Bewohner haben Kommazahlen (z. B. `x: 22.5, y: 37.5`) – das Feld ist `floor(x), floor(y)`.
- Orte (`orte[].x/y`) sind Feldkoordinaten (ganze Zahlen); ihre Mitte ist `+0.5`.

## `GET /api/karte`

```json
{
  "breite": 64, "hoehe": 64,
  "zeilen": ["...TTT~~..", "..."],
  "gelaende": {".": "Wiese", "T": "Wald", "~": "Fluss", "=": "Brücke", ":": "Weg",
               "\"": "Feld", "^": "Fels", "#": "Dorfplatz"},
  "orte": [{"id": 3, "art": "brunnen", "name": "Brunnen", "x": 20, "y": 35, "vorrat": {}}, "…"]
}
```

- `zeilen[y][x]` ist das Geländezeichen des Feldes. Nicht begehbar ist nur `~` (Fluss);
  die Brücke `=` ist begehbar.
- `orte[].art`: `brunnen`, `lager`, `schlafplatz` (Lagerfeuer), `feld`, `holzplatz`, `steinbruch`.
- Nur bei Feldern: `orte[].flaeche` = `{"x", "y", "breite", "hoehe", "zellen": [[x, y], …]}` – genau die
  Feldzellen, die zu diesem Feld gehören (sonst `null`).
- Gebäude (Phase 7) sind Orte mit `art` aus dem Baukatalog: `hütte`, `haus`, `scheune`, `unterstand`,
  `werkstatt` (später evtl. mehr – unbekannte Arten wie ein Haus darstellen). Zusätzlich:
  `flaeche` = bedeckte Kartenfelder `{"x", "y", "breite", "hoehe", "zellen"}` (1–4 × 1–3),
  `tuer` = `"n" | "o" | "s" | "w"` (zum nächsten Weg oder Platz), `fortschritt` 0…1 (1 = fertig),
  `besitzer` (Bewohner-IDs, leer = gehört allen), `verschlossen`. `x`/`y` des Ortes ist die Zelle vor
  der Tür – dorthin gehen die Bewohner. Bei anderen Orten sind diese Felder `null`. Gebäude stehen
  nur auf Wiese, nie überlappend, mit einem Feld Abstand.

## WebSocket `/api/live`

Höchstens 5 Nachrichten pro Sekunde, nur wenn sich etwas geändert hat. Zwischen zwei Takten
können mehrere simulierte Stunden liegen – **Positionen weich interpolieren** (z. B. über
0,2 s); springt jemand weiter als etwa 12 Felder, nicht gleiten, sondern versetzen.

```json
{
  "typ": "takt",
  "status": {"tick": 2453, "zeit": "Tag 103 · Sommer · Jahr 1 · 05:00", "jahr": 1,
             "jahreszeit": "Sommer", "tag_im_jahr": 103, "stunde": 5, "pausiert": false,
             "tempo": 5.0, "lebend": 20, "verstorben": 0, "lage": {"duerre": {"staerke": 0.7, "bis": 4320}},
             "lebensjahre_pro_jahr": 4},
  "bewohner": [{"id": 6, "name": "Berta", "geschlecht": "w", "alter": 33, "x": 22.71, "y": 37.04,
                "lebendig": true, "taetigkeit": "holzen", "ziel": 5,
                "beduerfnisse": {"saettigung": 81.0, "durst": 64.5, "energie": 52.0, "gesundheit": 100.0},
                "krankheit": 0.0, "zustand": "gut"}],
  "lager": {"nahrung": 3076.0, "holz": 2001.0, "stein": 301.0},
  "felder": {"1": {"aussaat": 100.0, "ertrag": 1166.0}},
  "bauten": {"12": {"art": "haus", "name": "Bertas Haus", "flaeche": {"x": 14, "y": 30, "breite": 3, "hoehe": 2},
                    "tuer": "o", "fortschritt": 0.4, "besitzer": [6], "verschlossen": false}},
  "ereignisse": [{"id": 87, "tick": 2450, "zeit": "…", "art": "krankheit",
                  "text": "Berta ist krank geworden.", "beteiligte": [6], "daten": {}}]
}
```

- `status.lebensjahre_pro_jahr` (Phase 8.1): So viele Lebensjahre vergehen in einem Simulationsjahr; `alter`
  ist in Lebensjahren. Ältere Welten haben 1.
- `"hallo"` hat dieselben Felder (mit `"ereignisse": []`) plus `"letzte_id"`.
- `ereignisse` enthält nur **Neues** seit der letzten Nachricht – nie doppelt, nie verloren.
- `taetigkeit`: `frei`, `unterwegs`, `trinken`, `essen`, `schlafen`, `ruhen` (krank oder
  ausruhen, am Lagerfeuer), `säen`, `ernten`, `holzen`, `sammeln`, `steine`, `reden` (im
  Gespräch – Sprechblase), `besuchen` (geht zu einer Verabredung), `verweilen` (bleibt an einem
  Ort, `ziel` = der Ort), `umherstreifen` (streift durch die Gegend), `tot`.
  `tauschen` (wartet beim anderen auf Antwort), `versammlung` (auf einer Versammlung, `ziel` = Ort),
  `bauen` (an einer Baustelle, `ziel` = das Gebäude; zum Material-Holen `unterwegs` mit `ziel` = Lager),
  `einbrechen` (an einem verschlossenen Gebäude, `ziel` = das Gebäude, etwa eine Stunde),
  `werkzeug` (stellt in der Werkstatt Werkzeug her, `ziel` = Werkstatt). Unbekannte Werte wie `frei` behandeln – mit
  Phase 6 kommen weitere hinzu.
- `schlafplatz`: gewählte Hütte/Haus (Ort-ID) oder `null` = Lagerfeuer. Nachts schläft der Bewohner
  dort (`ziel` = Gebäude, er steht an der Tür), wenn es fertig, offen bzw. erlaubt und nicht voll ist
  (Hütte 2, Haus 4 Plätze) – sonst am Lagerfeuer.
- `habe`: eigene Habe, z. B. `{"nahrung": 3, "holz": 12}` (leer = nichts). Das Lager gehört allen.
- `handlung`: heute gewählte Handlung eines KI-Bewohners (`holzen`, `gehen`, `aufsuchen`,
  `umherstreifen`, `ausruhen`, `nichts` …) oder `null` (Regeln) – z. B. für ein Symbol.
- `vorhaben`: was ein KI-Bewohner heute vorhat, frei formuliert (leer ohne KI) – z. B. für eine
  Gedankenblase neben `gedanke`. Ändert sich tagsüber, wenn er auf ein Ereignis reagiert.
- `ziel`: ID des Ortes, zu dem jemand geht oder an dem er ist (oder `null`).
- Verstorbene bleiben in der Liste (`lebendig: false`, `taetigkeit: "tot"`) – z. B. als Grab zeigen.
- Tageszeit für Licht: `status.stunde` (0–23); nachts schlafen alle am Lagerfeuer.
- Jahreszeit für Felder/Bäume: `status.jahreszeit`; Felder: `felder[id].aussaat` (0–100 %),
  `ertrag` (Portionen, voll ≈ 3500).
- `bauten`: **alle** Gebäude mit allem, was zum Aufstellen nötig ist (so entsteht ein neues Gebäude
  ohne neues Laden der Karte). Baustufen nach `fortschritt`, siehe Vorschlag in
  wuensche-schnittstelle.md. Ereignis `bau`: `daten.stand` = `begonnen` oder `fertig`,
  `daten.ort`, `daten.bauart`. Holt jemand Baumaterial aus dem Lager, kommt `nehmen` mit `daten.bau` =
  Gebäude-ID. Nehmen/Ablegen an einer Scheune: `nehmen`/`ablegen` mit `daten.ort` = Scheune
  (Vorrat in `bauten[id].vorrat`). Ereignis `einbruch`: `beteiligte` = [Einbrecher], `daten.ort`, `ware`,
  `menge`, `heimlich`. `bau` mit `daten.stand = "verwaltet"`: abgeschlossen/geöffnet, jemand eingelassen
  oder ausgesperrt, weitergegeben (`daten.verschlossen`, `besitzer`, `eingelassen`). Ereignis
  `werkzeug`: ein Stück fertig (`daten.ort` = Werkstatt). `habe` und `lager` können `werkzeug` enthalten
  (auch Bruchteile – es nutzt sich ab).
- Ereignis `partnerschaft` (Phase 8.2): `beteiligte` = [wer vorschlägt bzw. beendet, der andere],
  `daten.stand` = `angenommen`, `abgelehnt` oder `beendet`.
- Ab Phase 8.6 an jedem Bewohner (Takt und `/api/bewohner`): `eltern` (IDs: Mutter, Vater; leer bei
  Startbewohnern), `partner` (IDs), `schwanger` (bool). Für die Größe der Figur: `alter` in Lebensjahren
  (Kinder unter 14 kleiner zeichnen). `GET /api/bewohner/{id}` hat zusätzlich `familie` (eltern, partner,
  kinder mit Name/Alter, schwanger, kinderwunsch) und `fertigkeiten` (0–1) mit `fertigkeit_namen`.
- Ereignisse `schwanger` (`beteiligte` = [Mutter, Vater]) und `geburt` (Phase 8.3): `beteiligte` =
  [Kind, Mutter, Vater], `daten.geschlecht`. Das Kind erscheint ab dem nächsten Takt in `bewohner`
  (`alter` 0, `eltern` im Profil). Kleinkinder unter 6 Lebensjahren haben `taetigkeit` `spielen` oder
  `schlafen` und stehen genau dort, wo Mutter oder Vater stehen – die Anzeige sollte sie daneben setzen.

## Steuern (optional)

`POST /api/steuerung` (`{"aktion": "pause" | "weiter" | "tempo", "tempo": 10}`) und
`POST /api/eingriff` (`{"art": "duerre" | "regen" | "seuche" | "vorrat", …}`). Im Netz braucht
das den Zugangsschlüssel im Kopf `X-Eden-Schluessel`; `GET /api/rechte` sagt, ob er nötig ist.

## Kommt in Phase 4 noch hinzu

- ~~Gedanken und Pläne der KI-Bewohner~~ – da: `bewohner[].gedanke` im Live-Bild (Gedanke aus
  dem heutigen Tagesplan, leer ohne KI) – für Sprechblasen wie im Zielbild. Mehr im Profil
  `GET /api/bewohner/{id}`: `ziel_text`, `plan` (arbeit, essen, treffen, getroffen, gedanke),
  `beziehungen` (zuneigung/vertrauen −1…1, notiz), `rueckblicke`, `ki` (Modell, Kosten).
- KI-Kosten: `GET /api/ki` (Budget, Kosten je Simulationstag und je echter Stunde beim aktuellen
  Tempo, Anfragen je Zweck, Modelle). Modell eines Bewohners ändern (mit Schlüssel):
  `POST /api/bewohner/{id}/modell` mit `{"modell": "openrouter:…" | "regeln" | null}` (null = Standard).
- Was gerade gesagt wird: `bewohner[].rede` = `{"mit": 7, "text": "…"}`, solange das Gespräch läuft
  (erst der Satz des Ansprechenden, dann die Antwort des anderen), sonst `null`. Das Ereignis
  `gespraech` kommt wie bisher am Ende mit dem ganzen Wortwechsel.
- Tempo: `status.tempi` beginnt jetzt mit langsamen Stufen (1 Tag je Stunde = 24/3600 ≈ 0,0067).
- ~~Gespräche zwischen Bewohnern~~ – da: Ereignisart `gespraech`, `beteiligte` = [ansprechend,
  angesprochen], Text „A und B reden. A: „…“ – B: „…““, `daten.eindruck_a/eindruck_b`.
- Austausch (Phase 6.2): Ereignisarten `nehmen` (aus dem Lager oder von jemandem), `ablegen`
  (ins Lager), `geben`, `tausch` (`daten.angenommen` true/false), `heimlich` (heimlich genommen –
  im Protokoll sichtbar, die Bewohner wissen es nur, wenn sie es gesehen haben). `beteiligte` =
  [Handelnder, anderer], `daten.ware/menge` (bei Tausch auch `will_ware/will_menge`).
- Versammlungen und Dorfregeln (Phase 6.3): Ereignisart `versammlung` mit `daten.stand` =
  `einberufen` (Ankündigung, `daten.ort/stunde`), `ausgefallen` oder `beendet` (`daten.reden` =
  [[ID, Text], …], `daten.stimmen`, `daten.angenommen`); Ereignisart `regel` (neu, ersetzt,
  aufgehoben). `GET /api/regeln`: alle Regeln (auch aufgehobene) und die Versammlungen mit
  Teilnehmern, Reden (`reden: [{"id", "name", "text"}]`, `id` = Bewohner) und Ergebnis – z. B. für
  eine Ansicht der Versammlung am Ort.
- Gesellschaft (Phase 6.4, nur Messung): `GET /api/gesellschaft` – je Bewohner Ansehen
  (`zuneigung`/`vertrauen` = was die anderen im Schnitt von ihm halten, −1…1), `habe`, `gruppe`;
  `gruppen` (gegenseitige Zuneigung > 0,2), `netz` (alle gerichteten Beziehungen), `ungleichheit`
  (Gini der Habe), `lager`. Tägliche Messwerte (`/api/statistik`) zusätzlich: `zuneigung`,
  `vertrauen`, `gruppen`, `regeln`, `habe_nahrung/holz/stein`, `ungleichheit`.
- ~~Ziele ändern sich~~ – da: Ereignisart `ziel` (abends nach dem Rückblick), `beteiligte` = [Bewohner],
  Text „A hat ein neues Ziel: …“, `daten.vorher` = bisheriges Ziel (leer beim ersten).
