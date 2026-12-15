# Phasenplan

Gesamtplan: siehe Planungsdokument „PROJECT EDEN – Gesamtplan“.

## Phase 1 – Fundament (abgeschlossen 26.11.2026)

Abnahme: Die Welt tickt ein Jahr ohne Fehler und ist wieder ladbar.

- [x] **1.1 Grundgerüst** – Ordnerstruktur, Python-Paket, Einstellungen, Tests, private GitHub-Ablage.
      Fertig, wenn `python -m eden` läuft und die Tests grün sind.
- [x] **1.2 Datenmodell** – Welt, Bewohner, Ereignisse als Datenklassen, SQLite-Schema.
      Fertig, wenn eine Welt gespeichert und identisch wieder geladen werden kann.
- [x] **1.3 Zeitschleife** – Ticks, Tag/Jahreszeit/Jahr, fester Zufalls-Startwert, Ereignisprotokoll.
      Fertig, wenn gleicher Startwert exakt den gleichen Verlauf ergibt.
- [x] **1.4 Kommandozeile** – `eden neu`, `eden lauf --tage 30`, `eden protokoll`.
      Fertig, wenn die Welt ohne Code bedienbar ist.
- [x] **1.5 Abnahme** – ein Jahr laufen lassen, abbrechen, fortsetzen, vergleichen.

## Phase 2 – Lebenssimulation (abgeschlossen 27.11.2026)

Abnahme: Das Dorf überlebt ein Jahr ohne KI; eine Dürre führt spürbar zu Hunger.

- [x] **2.1 Karte** – Gelände (Wiese, Wald, Fluss mit Brücke, Felder, Fels, Dorfplatz) und Orte
      (Brunnen, Lager, Felder, Holzplatz, Steinbruch) aus dem Startwert; `eden karte`.
- [x] **2.2 Bedürfnisse** – Hunger, Durst und Müdigkeit wachsen; Mangel schadet der Gesundheit.
- [x] **2.3 Handeln nach Regeln** – Bewohner gehen gezielt zu Brunnen, Lager, Schlafplatz.
- [x] **2.4 Arbeit und Vorräte** – Felder (je nach Jahreszeit), Holz, Stein, Lagerbestände.
- [x] **2.5 Krankheit und Tod** – endgültiger Tod, Krankheiten, Unfälle, Altersschwäche, Konstitution.
- [x] **2.6 Eingriffe** – `eden eingriff duerre | regen | seuche | vorrat`, im Protokoll mit allen Werten.
- [x] **2.7 Abnahme** – zwei stabile Jahre ohne Eingriff, ein Hungerjahr mit Dürre (3 Welten).

## Phase 3 – Kommandozentrale (abgeschlossen 27.11.2026)

Abnahme: Alles im Browser beobachtbar und steuerbar.
Technik: FastAPI-Server (nur als Zusatz `[server]`, der Kern bleibt ohne Fremdpakete),
Oberfläche in HTML/JavaScript/Canvas ohne Build-Schritt; dieselbe API nutzt später Godot.

- [x] **3.1 Server-Grundgerüst** – `eden server`, Welt läuft im Hintergrund, Pause/Tempo,
      Schreibsperre gegen gleichzeitige Schreiber, `/api/status`, `/api/steuerung`, `/docs`.
- [x] **3.2 Lese-Schnittstelle** – `/api/karte`, `/api/bewohner`, `/api/bewohner/{id}`, `/api/protokoll` (Filter: letzte, nach_id, art, bewohner).
- [x] **3.3 Live-Verbindung** – WebSocket `/api/live`: „hallo“ + „takt“ (max. 5/s, nur bei Änderung), Ereignisse vollständig und einmalig.
- [x] **3.4 Karte im Browser** – Gelände, Felder je Saison, Orte mit Namen, Bewohner live, Tag/Nacht,
      Zoomen/Verschieben, Auswahl per Klick.
- [x] **3.5 Profile und Protokoll** – Bewohnerliste (sortierbar, mit Verstorbenen), Profil mit Persönlichkeit,
      Konstitution, Erlebnissen; Protokoll mit Kategorien, „nur ausgewählter Bewohner“, Zurückblättern; Gräber.
- [x] **3.6 Steuerung und Eingriffe** – Pause/Tempo in der Leiste, God-Mode-Leiste mit Dialogen,
      Zugangsschlüssel (lokal frei, im Netz Pflicht), `/api/eingriff`, `/api/rechte`.
- [x] **3.7 Statistiken** – tägliche Messwerte (Schema 6), `/api/statistik`, Reiter „Statistik“ mit
      fünf Verlaufsdiagrammen, Eingriffsmarken, synchronem Fadenkreuz und Tabellenansicht.
- [x] **3.8 Abnahme** – Browser-Abnahmetest (Playwright, 10/10 stabil), sauberes Beenden per SIGTERM,
      Dienstdatei `deploy/eden.service`, Anleitung `docs/betrieb-proxmox.md`.

## Phase 4 – KI-Bewohner

Abnahme: 20 Bewohner leben ein Jahr mit KI, Kosten gemessen – danach Version 0.1.
Start mit Qwen 3.7 Flash (OpenRouter), Budget 5 $, Bewohner denken Deutsch (siehe Entscheidungen).

- [x] **4.1 Modell-Gateway** – Anbieter (OpenRouter, Ollama, eigene Adresse), parallele Anfragen,
      Budgetlimit, Protokoll jeder Anfrage (Tokens, Kosten), Test-Modell, `eden ki status|test`,
      automatische Datenbank-Aktualisierung ab Schema 6.
- [x] **4.2 Gedächtnis** – Erinnerungen aus Ereignissen (persönlich oder dorfweit, Wichtigkeit 1–10),
      Arbeitsgedächtnis 200, Auswahl nach Frische/Wichtigkeit/Bezug, `eden bewohner N --erinnerungen 10`.
- [x] **4.3 Tagesplan** – morgens um 5 Uhr KI-Plan (Arbeit, sparsam essen, Treffen, Gedanke, Ziel),
      Welt wartet um 7 Uhr kurz; erster echter Lauf: 20/20 Pläne, 0,00053 $.
- [x] **4.4 Begegnungen und Gespräche** – verabredet oder spontan (Offenheit), 3 Anfragen je Gespräch
      mit dem Modell der jeweiligen Seite, Erinnerung aus eigener Sicht, Zuneigung/Vertrauen/Notiz.
- [x] **4.5 Rückblick** – abends um 21 Uhr eine Anfrage je Bewohner: Rückblick als Erinnerung
      (trägt Wichtiges weiter), Ziel behalten oder neu (Ereignis `ziel`), bis zu 3 Meinungen in
      kleinen Schritten; morgens wartet die Welt kurz, damit der Plan das neue Ziel kennt.
- [x] **4.6 Oberfläche** – Profil „Denken“ (Gedanke, Ziel, Plan, Rückblicke, Meinungen), Gedanke
      im Tooltip, Modellwahl je Bewohner (schaltet KI bei Bedarf zu), Reiter „KI“ mit Budget und
      Kosten je Simulationstag/-jahr und je echter Stunde, Tempostufen bis 1 Tag je Stunde.
- [x] **4.7 Wiederholbarkeit** – jede Antwort mit Schlüssel und Tick der Nutzung aufgezeichnet,
      Starts mit KI-Einstellungen (Schema 11), Modellwechsel im Protokoll; beim Beenden werden
      ausstehende Pläne/Rückblicke noch genutzt; `eden nachspielen` wiederholt einen Lauf ohne
      Kosten und vergleicht – echter Qwen-Lauf (3 Tage, Dürre, 2 Abschnitte): identisch.
- [x] **4.8 Abnahme** – 20 Bewohner, ein Jahr, Kosten gemessen → Version 0.1 (Bericht: `docs/abnahme-phase4.md`).

## Phase 5 – 3D-Ansicht (Windows-PC, läuft parallel)

Godot-Ansicht der laufenden Welt über `/api/karte` und `/api/live`; Wünsche an die Schnittstelle in
`docs/wuensche-schnittstelle.md`.

## Phase 6 – Gesellschaft

Grundsatz (siehe Entscheidungen 28.11.2026): Die Welt schafft **Möglichkeiten**, sie schreibt kein
Verhalten vor. Was die Bewohner daraus machen – teilen oder horten, Regeln beschließen oder brechen –
bleibt offen und wird nicht korrigiert. Die Welt prüft nur, ob etwas **machbar** ist (Vorrat da,
Person in der Nähe, wach), und sie meldet, wer was **sehen** konnte.

Abnahme: Ein Dorf mit 20 KI-Bewohnern läuft 90 Tage; alle neuen Möglichkeiten werden von den Bewohnern
benutzt (gemessen wird, *dass* und *wie oft* – nicht, ob das Ergebnis „gut“ ist). Kosten bleiben unter
2 $ je Simulationsjahr.

- [x] **6.1 Freies Handeln** – Statt einer festen Arbeitsliste beschreiben die Bewohner im Tagesplan
      frei, was sie vorhaben, und wählen dazu Handlungen aus einem Vorrat, den die Welt anbietet:
      arbeiten (wie bisher), zu einem Ort oder einer Person gehen, jemanden aufsuchen und reden,
      ausruhen, umherstreifen, nichts tun. Dazu kurze Anlässe am Tag, bei denen ein Bewohner auf etwas
      reagieren kann, das passiert ist (jemand spricht ihn an, ein Unfall, eine Versammlung), statt
      nur morgens und abends zu denken. Die Welt prüft die Machbarkeit; Unmögliches wird mit Grund
      abgelehnt und gemerkt. Im Protokoll und in der Ansicht: `vorhaben` (der freie Satz) und die
      gewählte Handlung.
- [x] **6.2 Besitz und Austausch** – Jeder Bewohner hat eigene Habe (Nahrung, Holz, Stein, die er
      trägt oder an seinem Schlafplatz hat); das Lager bleibt gemeinsam, solange niemand etwas
      anderes beschließt. Neue Handlungen: nehmen, ablegen, geben, schenken, tauschen (mit Angebot
      und Antwort), auch heimlich nehmen. Die Welt meldet nur, wer es gesehen hat – Ehrlichkeit,
      Diebstahl, Großzügigkeit entstehen aus den Bewohnern. Beziehungen und Gedächtnis erfahren davon
      wie von Gesprächen.
- [x] **6.3 Versammlungen und Dorfregeln** – Jeder Bewohner kann eine Versammlung einberufen (Ort,
      Zeit, Anliegen). Wer kommt, entscheidet jeder selbst. Dort: Vorschlag, Aussprache in wenigen
      Runden, Abstimmung (Mehrheit der Anwesenden). Beschlossene Regeln sind Text in der Welt
      (`regeln`), stehen in den Prompts aller Bewohner und können wieder geändert oder aufgehoben
      werden. Die Welt setzt keine Regel selbst durch – Befolgen, Brechen, Bestrafen ist Sache der
      Bewohner (über 6.1/6.2). Auch Ämter („wer verteilt das Lager“) sind einfach beschlossene Regeln.
- [x] **6.4 Ansehen und Beobachtung** – Nur Messung und Anzeige, keine Regel: Ansehen eines
      Bewohners = was die anderen von ihm halten (aus den Beziehungen), Gruppen = wer sich mag und
      oft zusammen ist, Verteilung der Habe. Oberfläche: Reiter „Gesellschaft“ (Regeln mit Verlauf,
      Versammlungen, Netz der Beziehungen, Habe), Schnittstelle für die 3D-Ansicht
      (`bewohner[].handlung/vorhaben/habe`, Ereignisse `geben`, `tausch`, `nehmen`, `versammlung`,
      `regel`, `GET /api/regeln`). Nachspielen funktioniert weiter.
- [x] **6.5 Abnahme** – 90 Tage mit 20 KI-Bewohnern (Leitsatz Standard), Vergleich mit einem
      Kontrolllauf ohne die neuen Möglichkeiten; Bericht: welche Möglichkeiten wie oft genutzt
      wurden, Kosten, Fehler, Beispiele – ohne Wertung des Ergebnisses.
      Bericht: [`abnahme-phase6.md`](abnahme-phase6.md) – alle Möglichkeiten genutzt, 1,33 $ je
      Jahr, Nachspiel identisch. Kontrolllauf: `[ki] gesellschaft = false`.

## Phase 7 – Bauen (abgeschlossen 29.11.2026)

Grundsatz wie in Phase 6: Die Welt bietet an, was man bauen kann, und gibt Gebäuden feste,
körperliche Folgen (Entscheidung 28.11.2026: „reichere Wirkung“). Ob, was, wo und für wen gebaut
wird, wer hinein darf und was mit verschlossenen Türen geschieht, entscheiden die Bewohner.

Abnahme: Ein Dorf mit 20 KI-Bewohnern läuft ein Jahr; gemessen wird, ob und was gebaut wird, wie die
Gebäude genutzt werden und was es kostet (unter 2 $ je Jahr) – ohne Wertung.

- [x] **7.1 Gebäude in der Welt** – Baukatalog (Art, Grundfläche, Holz, Stein, Arbeitsstunden);
      ein Gebäude ist ein Ort mit `bau` (Art, Fläche, Tür, Fortschritt, Besitzer, verschlossen).
      Speichern, Nachspiel, Schnittstelle nach dem Vorschlag der 3D-Ansicht (`flaeche`, `tuer`,
      `fortschritt` in `/api/karte`, `bauten` im Takt), Ereignisse `bau`.
- [x] **7.2 Bauen als Handlung** – `bauen` im Tagesplan und bei Anlässen: neue Baustelle (Art, Name,
      wo, für wen) oder an einer bestehenden weiterbauen. Die Welt sucht einen freien Platz in der
      Nähe des Wunschorts, Material kommt aus der eigenen Habe oder dem Lager (sichtbar wie
      „nehmen“), mehrere können gemeinsam bauen. Unmögliches wird mit Grund abgelehnt.
- [x] **7.3 Wirkung** – Hütte/Haus: Wer darin schläft, friert im Winter nicht und erholt sich
      besser; Unterstand: Schatten (in der Dürre weniger Durst beim Ruhen); Scheune: eigener Vorrat
      am Gebäude; Werkstatt: dort Werkzeug herstellen (Holz + Stein), Werkzeug in der Habe erhöht
      den Arbeitsertrag und nutzt sich ab. Besitz: Wer baut, bestimmt „für mich / für alle / für
      Namen“; Besitzer können abschließen und andere einlassen. In ein verschlossenes Gebäude
      kommt man nur durch Einbruch (dauert, Zeugen sehen es, der Besitzer bemerkt es später).
- [x] **7.4 Ansicht** – Gebäude in Web-Karte und Reitern, 3D-Ansicht mit Baukasten (Windows-PC).
- [x] **7.5 Abnahme** – ein Jahr, 20 KI-Bewohner, Bericht wie 6.5.
      Bericht: [`abnahme-phase7.md`](abnahme-phase7.md) – 34 Gebäude fertig und genutzt, 1,37 $ je
      Jahr, Nachspiel identisch; ein Rundungsfehler beim Bauen gefunden und behoben.

## Phase 8 – Generationen (abgeschlossen 29.11.2026)

Grundsatz wie in Phase 6 und 7: Die Welt bietet Partnerschaft, Kinder und Lehren als **Möglichkeiten** an
und prüft nur, ob sie körperlich gehen (Alter, Geschlecht beim Kind, Gesundheit, Nähe). Ob, mit wem und
wie viele, entscheiden die Bewohner (Entscheidungen 29.11.2026).

Abnahme: Ein Dorf mit 20 KI-Bewohnern läuft mehrere Simulationsjahre; gemessen wird, ob Partnerschaften
entstehen und enden, ob Kinder geboren werden, aufwachsen und selbst denken und ob Fertigkeiten
weitergegeben werden, und was es kostet – ohne Wertung.

- [x] **8.1 Lebenszeit** – `[welt] lebensjahre_pro_jahr` (Standard 4 für neue Welten, ältere Welten 1):
      Alle altern gleich schneller, Jahreszeiten und Ernte bleiben. Alter, Geburtstage, Altersschwäche
      und Anfälligkeit rechnen in Lebensjahren. Gespeichert in der Welt (Schema 16), Schnittstelle zeigt es.
- [x] **8.2 Partnerschaft** – Vorschlag und Antwort wie beim Tausch (`partnerschaft`: vorschlagen,
      annehmen/ablehnen, beenden), für jedes Paar. Steht in Prompt, Profil und Protokoll; mehrere
      gleichzeitig oder Treue regelt die Welt nicht, das ist Sache der Bewohner.
- [x] **8.3 Kinder** – Nur wenn beide es wollen (`kind: true` im Tagesplan beider Partner), Mann und Frau,
      Frau 16–45 und Mann ab 16 Lebensjahren, beide gesund. Dann je Lebensmonat eine Chance, eine
      Schwangerschaft dauert 9 Lebensmonate. Das Kind bekommt einen Namen von den Eltern (sonst aus der
      Namensliste), Persönlichkeit und Konstitution gemischt aus beiden mit Zufall, und `eltern`.
- [x] **8.4 Aufwachsen** – Unter 6 Lebensjahren nach Regeln: bleibt bei einem Elternteil, isst und schläft
      mit, braucht weniger Nahrung. Ab 6 denkt es mit KI (das Alter steht im Prompt), darf aber noch nicht
      bauen und nicht schwer arbeiten (holzen, Steine); ab 14 alles. Erwachsene sehen, wer ihre Kinder sind.
- [x] **8.5 Fertigkeiten und Lehren** – Fertigkeit 0–1 je Arbeit (Feld, Holz, Stein, Sammeln, Bauen,
      Werkzeug), wächst durch Übung und erhöht den Ertrag. Startbewohner bringen nach Alter etwas mit.
      `lehren`: Wer gemeinsam mit jemandem arbeitet und es ihm beibringt, lässt ihn schneller lernen –
      beide verlieren dabei etwas Ertrag. Erzählen bleibt wie bisher über Gespräche.
- [x] **8.6 Ansicht** – Partner, Kinder, Eltern, Schwangerschaft, Fertigkeiten in Schnittstelle,
      Web-Ansicht und Statistik (Familien, Altersaufbau); Wünsche der 3D-Ansicht (Kinder kleiner).
- [x] **8.7 Abnahme** – auf Wunsch des Nutzers ohne Kosten mit dem Test-Modell (3 Jahre, Nachspiel);
      ein Lauf mit echter KI folgt im Dauerbetrieb (Phase 9). Bericht: [`abnahme-phase8.md`](abnahme-phase8.md).

## Phase 9 – Dauerbetrieb und Beobachtung (Version 1.0)

Entscheidungen 29.11.2026: Die Welt läuft im Proxmox-Container des Nutzers; andere sollen Eden selbst
betreiben können – auf dem eigenen Linux-Rechner oder einem gemieteten Server. Erst eine Welt, erst
beobachten (Vergleiche von Leitsätzen und Modellen später, nach dem, was sich zeigt). Die Kosten
begrenzt ein einstellbares Monatslimit.

- [x] **9.1 Monatslimit** – `[ki] budget_monat_usd` (Kalendermonat, UTC): erreicht → Regeln bis zum
      Monatswechsel; zusätzlich zum Gesamtbudget. Anzeige im Reiter „KI“ und in `eden ki status`.
- [x] **9.2 Dauerbetrieb** – Tempo als „Simulationstage je echter Stunde“ in `config.toml`, Tempo und
      Pause überstehen einen Neustart, Dienstdatei mit sicherem Standard (1 Tag je Stunde statt
      Höchsttempo), tägliche Sicherung der Datenbank.
- [x] **9.3 Proxmox** – Anleitung auf den Stand bringen: Schlüssel, Modell, Monatslimit, Tempo,
      Aktualisieren (`git pull` + Neustart), Sicherung und Wiederherstellen.
- [x] **9.4 Für andere** – Anleitung für den eigenen Linux-Rechner und für einen gemieteten Server
      (Absicherung: Zugangsschlüssel, HTTPS über einen Reverse-Proxy, Firewall). Was für eine
      Veröffentlichung des Repositorys noch zu klären ist (Lizenzen der Modell-Pakete, Geheimnisse):
      [`betrieb-selbst.md`](betrieb-selbst.md), der Veröffentlichungsprüfung.
- [ ] **9.5 Version 1.0** – README, Versionsnummer, Abnahme: die Welt läuft eine Woche ohne Eingriff
      im Dauerbetrieb, Kosten im Monatslimit. Vorbereitet: `eden bericht` (Laufzeit, Kosten je Monat,
      Fehler, Geschehen) und Vorgehen in [`abnahme-phase9.md`](abnahme-phase9.md); offen: die Woche selbst.

## Phase 10 – Für alle: herunterladen, einstellen, starten

Ziel (Wunsch des Besitzers, 09.12.2026): Das Projekt wird auf GitHub öffentlich nutzbar – so
benutzerfreundlich und „untechnisch“ wie möglich, damit man schnell eine Welt startet.
Entscheidungen: Launcher als Startseite im Browser; zwei Windows-Pakete; zuerst nur Windows
(Mac/Linux weiter über Python); im Launcher die Wege „ohne KI“, „lokal“ und „OpenRouter“.

- [x] **10.1 Rückfallmodell** – für jedes Standardmodell einstellbar (`[ki] rueckfall`), nicht nur
      für den lokalen Anbieter: Ist das Modell besetzt, nicht erreichbar oder am Limit, antwortet das
      Rückfallmodell; ohne Rückfall wie bisher Regeln. Anzeige im Reiter „KI“, wie oft es einsprang.
- [x] **10.2 Anleitung „Modelle einbinden“** ([`modelle-einbinden.md`](modelle-einbinden.md)) – für Laien: ohne KI, lokal mit Ollama oder LM Studio
      (installieren, Modell laden, welche Größe für welche Grafikkarte), OpenRouter (Konto,
      Schlüssel, Limit), Rückfallmodell; für Fortgeschrittene Claude-Abo und eigene Dienste.
- [x] **10.3 Launcher** (`eden start`, `eden/server/launcher.py`) – Startseite im Browser, bevor eine Welt läuft: Welt anlegen (Name,
      Bewohnerzahl, Startwert würfeln), vorhandene fortsetzen; Modell wählen (lokale Modelle
      werden gesucht und aufgelistet, Test-Knopf), Rückfallmodell, Tempo, Monatslimit; dann
      „Welt starten“. Schreibt `config.toml`/`config.local.toml`, niemand muss sie öffnen.
- [ ] **10.4 Windows-Pakete** (gebaut von `.github/workflows/pakete.yml`; unter Linux mit PyInstaller erprobt, der Windows-Lauf steht aus) – die CI baut bei jeder Version zwei Downloads als GitHub-Release:
      „Eden“ (Welt + Browser-Ansicht 2D/3D) und „Eden mit 3D-Programm“ (zusätzlich die Windows-3D-App).
      Entpacken, `Eden.exe` doppelklicken – kein Python, kein Git.
- [ ] **10.5 3D-Programm** – Windows-Export der Godot-Ansicht, verbindet sich von selbst mit der
      laufenden Welt; im Launcher „im 3D-Programm ansehen“.
- [ ] **10.6 Erste Schritte** – README und eine kurze bebilderte Anleitung von Download bis erster
      Welt; vor dem Veröffentlichen die offenen Punkte aus der Veröffentlichungsprüfung.

## Später

Experimente – Vergleich von Leitsätzen und Modellen in parallelen Welten, nach dem, was die
Beobachtung im Dauerbetrieb zeigt. **Mit dem Dauerbetrieb (9.5) startet das eigentliche Experiment.**
