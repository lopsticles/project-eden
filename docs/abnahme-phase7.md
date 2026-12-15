# Abnahme Phase 7 – Bauen

Stand: 29.11.2026 · Versuch: `experiments/abnahme-0.3/` (Skript `lauf.sh`, Auswertung `auswertung.py`,
vollständige Zahlen in `auswertung.md`) · Programmstand des Laufs: 200798d

Gemessen wird, *ob* und *was* gebaut wird, wie die Gebäude genutzt werden und was es kostet. Ob das
Ergebnis „gut“ ist, wird nicht bewertet (offenes Experiment).

## Versuch

- 20 Bewohner, ein Jahr (360 Tage), Startwert 4711, keine Eingriffe, kein Kontrolllauf.
- Alle denken mit Qwen 3.7 Flash über OpenRouter, Leitsatz Standard, Höchsttempo (rund 2,5 Stunden).

## Ergebnis

- **Überlebt:** 20 von 20. 40 Erkrankungen, 18 Unfälle.
- **Kosten:** **1,37 $ je Simulationsjahr** (Ziel: unter 2 $), 18 184 Anfragen, davon 39 fehlgeschlagen
  (0,2 %, alle „kein gültiges JSON“). Antwortzeit Median 2,6 s.
- **Wiederholbarkeit:** `eden nachspielen` ergibt einen **identischen** Endzustand (0 $).

## Was gebaut wurde

| Art | begonnen | fertig | davon für alle | am Ende verschlossen |
| --- | ---: | ---: | ---: | ---: |
| Hütte | 13 | 12 | 1 | 10 |
| Haus | 8 | 5 | 1 | 5 |
| Scheune | 6 | 2 | 0 | 5 |
| Unterstand | 16 | 11 | 0 | 10 |
| Werkstatt | 5 | 4 | 1 | 4 |
| **Summe** | **48** | **34** | **3** | **34** |

18 von 20 Bewohnern haben mindestens eine Baustelle begonnen. „Bauen“ war in 11 % der Tagespläne die
gewählte Handlung. 7 der 14 unfertigen Bauten standen über 99 % (siehe Fehler unten).

## Wie die Gebäude genutzt wurden

Stunden aller Bewohner zusammen, beim Nachspielen mitgezählt:

| Nutzung | Stunden |
| --- | ---: |
| Schlafen in einer Hütte | 26 543 |
| Schlafen in einem Haus | 5 582 |
| Schlafen am Lagerfeuer oder draußen | 31 288 |
| Ruhen in Hütte oder Haus | 1 471 |
| Bauen | 4 180 |
| Mit Werkzeug in der Habe | 1 277 |
| Werkzeug herstellen | 21 |

- **Schlafen:** rund die Hälfte aller Schlafstunden in Gebäuden; am Ende hatten 15 Bewohner einen
  Schlafplatz in einer Hütte (11) oder einem Haus (4).
- **Verschließen:** 42 Mal abgeschlossen (52 Verwaltungshandlungen insgesamt). **Kein Einbruch**
  (zweimal eine Stunde „einbrechen“, kein Einbruch gemeldet).
- **Scheunen:** 2 fertig, am Ende fast leer (5 Nahrung in einer).
- **Werkstatt:** 5 Meldungen über hergestelltes Werkzeug; am Ende ist alles abgenutzt.
- **Unterstand:** keine Ruhestunden darin. Seine Wirkung gilt nur bei Dürre, die es in diesem Lauf nicht gab.

## Gesellschaft nebenbei

- 109 heimliche Entnahmen (1694 Nahrung bewegt), 90 offene, 14 Ablagen, 8 Geschenke, 2 Tauschangebote
  (beide abgelehnt).
- 5 Versammlungen einberufen, 3 abgehalten, **1 Dorfregel** (Tag 143): „Jegliche Androhung oder Anwendung
  von Gewalt unter Dorfbewohnern wird mit dem Ausschluss aus der Gemeinschaft bestraft.“ Beschlossen
  von 2 Anwesenden in Heinrichs Unterstand.
- Zuneigung und Vertrauen sinken das ganze Jahr gleichmäßig (Zuneigung −0,32 an Tag 90, −0,51 an
  Tag 180, −0,77 an Tag 360; 9 Paare zugeneigt, 330 abgeneigt).

## Fehler und Auffälligkeiten

- **Fehler in den Bauregeln (behoben nach dem Lauf):** Der fehlende Materialrest wurde auf eine Stelle
  gerundet. Blieb weniger als 0,05, galt nichts mehr als fehlend, und der Bau blieb für immer knapp
  unter fertig. Die Bewohner merkten sich dann „… war kein  mehr“ (71 Mal). Das hat diesen Lauf
  beeinflusst: Ein Teil der 7 Bauten über 99 % konnte nie fertig werden. Der Lauf wurde nicht
  wiederholt. Er lässt sich nur mit Stand 200798d exakt nachspielen.
- **Abgelehnt:** 1504 gemerkte Ablehnungen, 1001 davon „verschlossen“ (18 Bewohner). Wer ein verschlossenes
  Gebäude als Schlafplatz behält, bekommt die Meldung jede Nacht neu. 700 davon betreffen zwei Gebäude
  (`meine_huette (Richardis)`, `mein_eigenes_haus (Bernhard)`).
- **Gleiche Namen:** Viele nennen ihren Bau gleich („meine_huette“); die Welt hängt dann den Namen an.
  Wer später den kurzen Namen nennt, trifft das ältere Gebäude. Bei verschlossenen Türen betraf das
  nachweisbar nur 3 Fälle.

## Abnahme

Erfüllt: Es wurde gebaut (34 fertige Gebäude aller fünf Arten), die Gebäude wurden genutzt, die Kosten
liegen mit 1,37 $ je Jahr unter 2 $, das Nachspiel ist identisch.

Offen, ohne Lenkung:

- **Sinkende Beziehungen:** schon in 6.5 beobachtet (dort auch im Kontrolllauf). Ob das am Modell liegt
  oder eine Schieflage im Programm ist, ist weiter ungeprüft und sollte vor dem eigentlichen Experiment
  (Phase 9) geklärt werden.
- **Tägliche Wiederholung der Ablehnung „verschlossen“:** Sie füllt das Gedächtnis der Betroffenen. Ob
  die Welt das nur beim ersten Mal melden soll, ist eine Frage der Neutralität und wäre zu entscheiden.

## Nachtrag (29.11.2026): Prüfung der beiden offenen Punkte

Ausgewertet wurden die Aufzeichnungen dieses Laufs (ohne Kosten). Gefunden und behoben wurden vier Stellen, an denen das
Programm die Richtung mitbestimmt oder Altes wiederholt, dazu ein Satz in der Personenbeschreibung, der nicht vom Leitsatz
stammt (Einzelheiten: `entscheidungen.md`, 29.11.2026). Wie viel vom Sinken der Beziehungen danach bleibt, zeigt erst ein
neuer Lauf. Dieser Lauf lässt sich weiter nur mit Stand 200798d exakt nachspielen.

**Vergleichslauf** (`experiments/abnahme-0.4/`, 90 Tage, sonst wie oben, 0,29 $): Die Zuneigung an Tag 90 liegt
bei −0,18 statt −0,32, das Vertrauen bei −0,24 statt −0,32. Sie sinken also weiter, nur langsamer. In 52 % der
Begegnungen schweigt der Ansprechende, deshalb gibt es 192 statt 317 Gespräche. Nach Gesprächen ist der Eindruck
häufiger neutral (55 % statt 31 %). Rückblicke machen 20 % statt 54 % der Erinnerungszeilen aus, „verschlossen“
kommt 15-mal statt 97-mal vor. Es ist ein einzelner Lauf, also nur eine Tendenz. Der verbleibende Rückgang kommt
aus dem Erleben selbst (Modell, Leitsatz oder Dorf) und wird nicht weiter korrigiert. Zahlen: `experiments/abnahme-0.4/vergleich.md`.
