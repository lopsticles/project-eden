# Analyse der Testwoche (01.–08.12.2026)

Grundlage: Kopie der Live-Datenbank aus CT 150 vom 08.12.2026, 23:37 Uhr (Tick 14232, Welttag 593 =
Tag 233 im Herbst, Jahr 2), dazu `eden bericht --tage 7`. Im Container läuft Stand `0403205`; alle
später genannten Änderungen sind noch **nicht** eingespielt.

Leitlinie bleibt das offene Experiment: Bewertet wird nicht, *ob* die Bewohner gut handeln, sondern
wo die **Welt** ihnen etwas vorenthält, verzerrt oder unmöglich macht.

## 1. Was geschah – in Zahlen

| | Start | Tag 474 (Lager leer) | Ende (Tag 593) |
| --- | --- | --- | --- |
| Lebende | 20 | 20 | **6** |
| Nahrung im Lager | 3500 | 0 | 3382 |
| Nahrung privat (Habe) | 0 | ≈ 1250 | 3268 |
| Holz Lager / privat | 200 / 0 | 6400 / 29 800 | 7400 / 9600 |
| Stein Lager / privat | 0 / 0 | 2400 / 15 100 | 2400 / 5700 |
| Zuneigung / Vertrauen (Schnitt) | 0 / 0 | −0,6 / −0,7 | −0,7 / −0,7 |
| Paare / Kinder | 0 | 0 | 0 |
| Dorfregeln | 0 | 13 | 13 |

**14 Tote, 13 davon verhungert**, alle zwischen Tag 488 und 531 (Sommer, Jahr 2), eine an Krankheit.
Überlebt haben genau die, die Nahrung in der eigenen Habe hatten: Richardis (am Ende 1850), Heinrich
(990), Bernhard (360), Berta, Friedrich, Ursula.

### Ablauf der Hungersnot

1. Jahr 1: Beide Felder sind nach 8 Tagen bestellt, die Ernte (Tag 184–186) bringt ≈ 6000 Portionen.
   **Wer erntet, darf mit `"ertrag": "behalten"` die Ernte selbst einstecken.** So landen ≈ 1900
   Portionen in privater Habe, vor allem bei Richardis.
2. Eingriffe nehmen dem Lager Nahrung weg: Tag 280 −600 (zusammen mit −15 000 Holz/−17 600 Stein), Tag 436/437
   −550, dazu ab Tag 436 eine Dürre (70 %, 30 Tage). Daneben gab es vier Seuchen (Tag 147, 215, 347, 485).
3. Tag 474: Das Lager ist leer, die nächste Ernte kommt erst an Tag 546, also 72 Tage später. Auf
   den Feldern stehen 2 × 368 Portionen, sie sind aber vor dem Herbst nicht zu ernten. Sammeln bringt 0,15
   Portionen je Stunde.
4. Die Hungernden bieten Tausch an: 50–100 Stein oder 5–50 Holz für **1** Nahrung, insgesamt 10
   Angebote. Alle werden abgelehnt, jedes Mal mit Misstrauen begründet („dein misstrauisches
   Lächeln“). Nur 3-mal wurde in der ganzen Woche etwas *geschenkt*.
5. Rechnung: Die ≈ 1250 privaten Portionen hätten bei ≈ 0,65 Portionen je Kopf und Tag die 72 Tage
   bis zur Ernte für alle überbrückt. **Die Nahrung war da, sie ging nur nicht dorthin, wo
   gehungert wurde.**

## 2. Warum keine Gemeinschaft entstand

Die Regeln für Meinungen sind symmetrisch (Gespräch ±0,2/±0,15, Rückblick ±0,05). Die Schieflage
liegt also nicht in den Zahlen, sondern darin, **was die Bewohner zu sehen bekommen** und **wie das
Gedächtnis arbeitet**.

### 2.1 Das Gedächtnis ist ein Echoraum
- **75 %** aller Erinnerungen (34 067 von 45 303) sind eigene Gedanken, Vorhaben, Rückblicke und Ziele.
  Tatsachen über andere (Gesehenes, Gespräche, Tausch) machen den kleinen Rest aus.
- Richardis' Tagesplan an Tag 471 zeigt das deutlich: Von 12 Erinnerungen sind 10 ihre eigene Idee,
  „Hedwig gewaltsam zu vertreiben“, jeden Tag neu formuliert. Dass das Dorf hungert, kommt
  darin nicht vor.
- Die Rückblick-Schleife (schon auf der Umbau-Liste) bestätigt eine Deutung jeden Abend aufs Neue.
  Erfundene Tatsachen halten sich so: Am Tag 281 gilt Agnes als „tot“, gestorben ist sie erst an
  Tag 505. Auch die „Mordgeschichte“ hat sich gehalten.

### 2.2 Die Bewohner sehen die Not der anderen nicht
- Der Tagesplan zeigt den eigenen Zustand und die Lagermenge („reicht für alle etwa 2 Tage“). Er zeigt aber
  **weder, wer hungert, noch, wer Vorräte hat**. Richardis hatte 570 Nahrung und wusste nicht,
  dass 13 Menschen verhungern. Die Hungernden wussten nicht, dass sie 570 hat. Deshalb boten sie
  ihr nie einen Tausch an.
- Tod ist ein Ereignis, Hunger nicht. Sichtbar wird die Not erst, wenn es zu spät ist.

### 2.3 Fast nur Konflikte erzeugen Erinnerungen
- Die Welt erzeugt Erinnerungen vor allem bei **Entnahmen**: 2300 „X sah: Y nimmt … aus dem Lager“.
  Dabei fehlt der Zweck. Wer Holz für eine Baustelle holt, sieht für andere genauso aus wie ein Dieb.
- Gemeinsame Arbeit, gemeinsames Essen oder Hilfe hinterlassen **keine** Erinnerung. Die Welt
  vermerkt also nur das Trennende, nicht das Verbindende. Das ist eine Schieflage der Welt und keine
  Lenkung durch die Bewohner.

### 2.4 Das Modell verstärkt das
Bewertung von Gesprächen und Rückblicken je Modell:

| Modell | Gespräch unfreundlich : freundlich | Rückblick Vertrauen weniger : mehr |
| --- | --- | --- |
| qwen3.7-flash (17 Bewohner) | 982 : 177 (5,5 : 1) | 6000 : 860 (7 : 1) |
| deepseek-v4.1-flash (Cedric) | 60 : 42 | 310 : 101 |
| claude:haiku (Eberhard) | 88 : 16 | 257 : 77 |
| claude:sonnet (Dietrich) | 58 : 83 | 207 : 87 |

Qwen dramatisiert stark: Gewalt, Dominanz, Morde. Bei 17 von 20 Bewohnern bestimmt dieses Modell
den Ton des ganzen Dorfes. Nur Sonnet bewertet Gespräche überwiegend freundlich. Im Rückblick werden aber
alle Modelle negativer, und das spricht für die Ursachen aus 2.1–2.3.

### 2.5 Weitere Hürden
- **Partnerschaft:** 12 Anträge, 12 Ablehnungen. Vertrauen und Zuneigung waren zu der Zeit schon tief
  im Minus. Ohne Paare gibt es keine Kinder und keinen Haushalt, also auch keine kleinste Einheit, die teilt.
- **Rahmen der Person:** „Überlebe und entwickle dich – und finde den Sinn deines Lebens.“ Der erste
  Auftrag ist das eigene Überleben. Die Charakterwerte stehen nackt da („Verträglichkeit niedrig“),
  und Qwen spielt sie überzeichnet aus.
- **`"ertrag": "lager|behalten"` ist ein Pflichtfeld in jedem Tagesplan.** Jeden Tag muss jeder neu entscheiden,
  ob er seine Arbeit mit dem Dorf teilt. Der Anteil von „behalten“ steigt von 35 % (Tag 0–99) auf
  85 % (ab Tag 500).
- **Bauen:** Der Katalog fragt bei jedem Bau „für mich oder alle“ und ob verschlossen werden soll. Es entstanden
  Festungen, Schattenburgen und 10 Scheunen bzw. Lagerhäuser, die fast alle leer und verschlossen sind. Gebaut wurden sie
  oft mit Material aus dem gemeinsamen Lager, was den Diebstahlverdacht nährt.

## 3. Warum das Zählen des Lagers so wichtig war

Alle **13 Dorfregeln** betreffen das Lager: Listen, Gegenzeichnen, Zeugen, Zählen. Auch die
Versammlungen hatten fast nur dieses Thema. Die Ursachen liegen in der Welt:

1. **Die Welt führt keine Liste.** Wer was entnimmt, erfahren nur Zeugen in der Nähe; heimliche
   Entnahmen sieht fast niemand. Die Bewohner sehen jeden Morgen nur eine Zahl, die sich ändert. Also
   wollen sie eine Liste und beschließen sie. **Die Welt kann sie nicht umsetzen.** Darum wird dieselbe
   Regel achtmal neu formuliert, immer schärfer (Zeugen → Gegenzeichnung → drei Zähler → Schutz für
   Anzeigende).
2. **Unerklärliche Verluste.** Bei den Eingriffen verschwanden auf einmal 15 000 Holz, 17 600 Stein und
   1150 Nahrung. Die Bewohner erleben das nur als „Das Lager verändert sich“. Es gibt keinen Grund und
   keinen Täter, also suchen sie einen. Regel 5 folgt 22 Tage nach dem großen Eingriff.
3. **Das Lager ist das einzige Gemeinsame.** Es gibt nichts anderes, worüber man gemeinsam entscheiden
   könnte. Versammlungen können nur über Regeln abstimmen, nicht über Beschlüsse wie „Heinrich gibt
   zurück“ oder „wir verteilen heute“. Das steht schon auf der Umbau-Liste.
4. **Regeln haben keine Folgen.** „Stimmrecht entziehen“, „Zeugen bestätigen“ oder „nach Haushaltsgröße
   verteilen“ sind Text. Niemand kann sie ausführen, und niemand sieht, ob sie eingehalten werden.
5. **Uhrzeit fehlt in Erinnerungen.** Regel 1 verbietet den Zugriff außerhalb der hellen Stunden. Wann
   jemand genommen hat, steht aber nicht in der Erinnerung. Ein solcher Vorwurf lässt sich nicht
   widerlegen (schon auf der Umbau-Liste).

## 4. Was die Bewohner wollten, die Welt aber nicht zuließ

Aus 489 abgelehnten Vorhaben und den Themen von 23 297 Gedanken und Vorhaben:

| Wunsch | Häufigkeit | Was die Welt tut |
| --- | --- | --- |
| zum **„Lagerhaus“** gehen | 67 Ablehnungen | Der Ort heißt „Lager“. Die Bewohner und ihre Regeln sagen „Lagerhaus“, die Welt versteht es nicht. |
| zum **Wald / Waldrand / Süden** | 27 | Es gibt nur „Holzplatz“, ohne Himmelsrichtungen. |
| `"tun": "teilnehmen"`, `"austausch"`, `"einberufen"`, `"lehren"` | 46 | Das sind gültige Felder, aber kein `tun`. Der Tag geht verloren. |
| „irgendwohin gehen“ ohne Ziel | 70 | wird abgelehnt |
| an einer fertigen Baustelle weiterbauen, Baustelle unter falschem Namen | ≈ 60 | doppelte Namen wie „(Cedric)“ (Umbau-Liste) |
| Material für eigenen Bau fehlt | ≈ 80 | Material wird nicht automatisch aus Habe oder Lager geholt |
| Werkzeug in verschlossener Werkstatt | 25 | behoben in c9d2055 (nicht eingespielt) |
| **Zählen / Liste führen** | 5 % aller Gedanken | Diese Handlung gibt es nicht. |
| **Anklagen / Beweise** | 8 % | Versammlungen können über keine Beschlüsse abstimmen. |
| **Gewalt / Vertreiben** | 6 % | Diese Handlung gibt es nicht. Das ist richtig so, aber es bleibt unbemerkt und läuft im Gedächtnis weiter. |
| **Verteilen** an mehrere (Regel 13) | | `geben` geht nur an eine Person. |
| **Nahrung erzeugen** außerhalb der Ernte | | Neue Felder gibt es nicht, Jagen und Fischen auch nicht, Sammeln ist fast wertlos. |

## 5. Technischer Teil (die drei Punkte aus der ersten Auswertung)

### 5.1 Fehler
| Fehler | Anzahl | Ursache |
| --- | --- | --- |
| HTTP 403 „Key limit exceeded (total limit)“ | 899 | Das **Gesamtlimit des OpenRouter-Schlüssels** war am 05.12. von 16:08 bis 22:41 UTC erreicht. In dieser Zeit (Welttag 358–377, Jahreswechsel und Aussaat) handelten alle OpenRouter-Bewohner nach festen Regeln. Die Aussaat klappte trotzdem. Das eigene Monatslimit (10 $) war **nicht** schuld, verbraucht waren 2,51 $. |
| Claude-Stundengrenze | 106 | Das gemeinsame Limit von 30/h, vor allem am 03.12. bei 6 Tagen je Stunde |
| HTTP 401 | 45 | 02.12. 00:41–00:46, Anlaufen ohne gültigen Schlüssel |
| kein gültiges JSON | 88 | qwen, 0,4 %, im erwarteten Rahmen |

### 5.2 Tempo-Phasen (Welttage je echtem Tag)
02.12.: 144 (bis ≈ 6 Tage/h) · 03.12.: 70 · 04.12.: 95 (ab 07:40 UTC 3 Tage/h) · 05.12.: 72 ·
06.12.: 72 · 07.12.: 72 · 08.12.: 67. Insgesamt 592 Welttage statt der geplanten ≈ 168.

### 5.3 Betrieb
22 Starts. Am 08.12. um 17:58 wurde der Container neu gestartet, danach stand die Welt auf
„pausiert“, bis sie von Hand fortgesetzt wurde. 7 Sicherungen sind vorhanden. Die Kosten betrugen 2,51 $
für 29 144 Anfragen.

### 5.4 Bekannte Fehler aus dem Lauf
- Tag 191: Die Zusage zur Versammlung galt der falschen Versammlung. Behoben in bbaa6e0.
- Tag 124: Im Lager stand −0,02 Nahrung (Rundung). Behoben in 89b32b7.
- Die Werkstatt hing bei 44,7 % (Rundungsfalle). Behoben in c9d2055.

## 6. Was die geplanten Änderungen bewirken

| Änderung (fertig, nicht eingespielt) | Wirkung auf die Befunde |
| --- | --- |
| bb216fb Aufbewahren-Grenze (30 ohne Gebäude, Hütte 150, Haus 300, Scheune frei) | **Zweischneidig.** Privates Horten wird begrenzt, es sei denn, man hat eine Scheune. Richardis hat zwei, sie würde ihre 1850 Portionen also *verschlossen* lagern. Das Grundproblem, dass niemand sieht, wer was hat, bleibt bestehen. Beim Einspielen ist das ein Bruch: ≈ 25 000 Holz und Stein gehen sofort ins Lager. |
| bbaa6e0 Versammlungs-Zusage | Mehr Versammlungen kommen zur Abstimmung. Ohne „Beschlüsse“ bleiben es aber nur Regeln. |
| ef458c4 / 195e017 Meinungsänderungen im Protokoll | Macht 2.4 künftig direkt messbar. |
| ba2a3e4 Beliebtheit als Balken | gut für die Beobachtung, ohne Wirkung auf die Welt |
| c9d2055, 89b32b7 | beheben Fehler, ohne Einfluss auf das Sozialverhalten |

Aus der Umbau-Liste treffen die Befunde direkt: **Rückblick-Schleife**, **Gespräche mit mehr
Themen**, **Versammlungs-Beschlüsse**, **Uhrzeit und Zweck in Erinnerungen**, **Gebäudenamen**,
**Partnerschaft eindeutig beschreiben**, **Vorgeschichte bei Entscheidungen über Personen**,
**Lagebild** und **gleiche Bedingungen für den Modellvergleich**.

## 7. Verbesserungsvorschläge

Alle Vorschläge sind neutral: Die Welt soll mehr zeigen und mehr zulassen, ohne den Bewohnern vorzuschreiben,
was sie tun.

**A. Sehen, was im Dorf los ist** (wichtigster Hebel)

*Umgesetzt am 09.12.2026 (`eden/simulation/anblick.py`), noch nicht im Container:* Sichtbare Not (hungrig/ausgehungert, durstig, krank/geschwächt, erschöpft) sieht man bis 8 Felder weit. Nahrung, Holz und Stein sieht man nur aus 3 Feldern Nähe und nur grob: „etwas“ ab 1, „viel“ ab 20 Nahrung bzw. 50 Holz oder Stein. Wer wach ist, merkt sich Auffälliges (Not oder „viel …“) je Person höchstens alle 3 Tage. Der Tagesplan zeigt „Gerade in deiner Nähe: …“, Gespräch und Tausch zeigen „Was du an X siehst: …“.
1. Im Tagesplan eine kurze **Dorflage**: wer sichtbar hungert, krank oder erschöpft ist (für alle sichtbar, wie im echten
   Dorf). Hunger wird zu einem Ereignis, das andere bemerken, nicht erst der Tod.
2. **Habe sichtbar machen**, mindestens in groben Stufen („hat viel Nahrung bei sich“), oder für die, die
   nahe sind oder im selben Haus wohnen.

**B. Ein Gedächtnis aus Tatsachen statt aus Selbstgesprächen**

*Umgesetzt am 09.12.2026, noch nicht im Container:* Zuerst mit festen Obergrenzen (höchstens 3 eigene Gedanken, Rückblick ohne frühere Rückblicke). Das hat der Nutzer verworfen: Die Welt soll nicht festlegen, was jemand behalten darf, sondern mehr zeigen. Jetzt gilt: Alles Erlebte ist zunächst Wahrnehmung des Tages; im Abend-Rückblick wählt die KI selbst, was sie behält und wie wichtig es ihr ist (`gedaechtnis.py`, `rueckblick.py`). Jede Erinnerung zeigt eine Tageszeit („gestern, abends“). In Tagesplan, Rückblick, Gespräch, Anlass und Versammlung steht, wie man zu jedem anderen steht (Zuneigung und Vertrauen). Neu sind außerdem `miteinander.py` (zusammen gearbeitet, gebaut, gegessen, gelehrt), `tagesgeschehen.py` (wen man wie lange wobei sah, was man selbst geschafft hat, warum ein Treffen nicht zustande kam), Mithören bis 3 Felder, Gesprächsumstände (Ort, Wetterlage, eigener Zustand), Paare, Kinder und wer wo schläft, Frieren im Winter, und bei Versammlungen die Namen der Anwesenden und wer wie stimmte (Handzeichen).
3. Rückblick ohne frühere Rückblicke; Vorhaben und Gedanken zählen weniger als Erlebtes. Feste Plätze im Prompt
   für Erlebnisse mit anderen.
4. Zeugen-Erinnerungen mit **Uhrzeit und Zweck** („nimmt 30 Holz für Dietrichs_Hütte, mittags“).
5. **Auch Verbindendes erinnern:** gemeinsam gearbeitet, gegessen, geholfen, geschenkt, gelehrt. So
   hinterlassen beide Seiten Spuren, nicht nur Konflikte.

**C. Was die Welt zulassen sollte**
*Umgesetzt am 09./10.12.2026, noch nicht im Container:* 6 (`lagerbuch.py`; im Tagesplan zusätzlich „seit gestern früh: Nahrung −40“), 7 (Eingriffe mit Ursache), 9 (Ortsnamen und `tun`-Verwechslungen, `handlungen.ausbessern`) und 11 (`ertrag` gilt, bis man es ändert). Am 10.12. auch 8: Eine Versammlung kann außer Regeln beschließen, aus dem Lager zu verteilen (je Person, so weit es reicht, mit Eintrag im Lagerbuch) und einen Bau für alle zu beginnen; Aufgaben bleiben Regeln, wer darin genannt ist, sieht „(betrifft dich)“. Im Austausch gibt es „verteilen“ aus der eigenen Habe an mehrere oder alle (man geht zu jedem hin). Offen: 10.

6. **Lagerbuch der Welt**: Jede Entnahme und Ablage, auch durch Eingriffe, wird mit Name, Menge, Zweck und
   Uhrzeit festgehalten. *Einsehen* kann es nur, wer im Lager ist; heimlich Genommenes steht nicht
   darin. Damit wird der häufigste Wunsch erfüllbar, ohne ihn zu erzwingen.
7. **Eingriffe erklären**: „Ratten haben Vorräte gefressen“, „ein Sturm hat das Holz verdorben“ statt
   „Das Lager verändert sich“. Oder Eingriffe für die Bewohner als Naturereignis kennzeichnen.
8. **Versammlungs-Beschlüsse** (Umbau-Liste) und **Verteilen** an mehrere oder alle in einem
   Austausch.
9. **Ortsnamen-Synonyme**: Lagerhaus→Lager, Wald/Waldrand→Holzplatz. `tun`-Fehlgriffe
   (teilnehmen/austausch/einberufen) in die passende Handlung übersetzen statt den Tag zu verlieren.
10. **Nahrung als Wirtschaft**: ein drittes Feld anlegen (Baukatalog), Sammeln realistischer machen, im
    Sommer ein Teil vorzeitig ernten. Heute hängt das Überleben von 20 Menschen an einer Ernte im Jahr
    mit ≈ 5 % Spielraum.
11. `"ertrag"` als **Gewohnheit** statt Pflichtfeld: Es gilt, bis man es ändert, wie beim Schlafplatz.
    Dann ist nicht mehr jeden Tag die Frage gestellt „teilst du heute?“.

**D. Für den Vergleich**
*13 und 14 erledigt am 10.12.2026:* Der Bericht führt „Schlüssel-Limit beim Anbieter erreicht“ als eigene Fehlerart mit Hinweis. Die Pause nach dem Container-Neustart am 08.12. war gewollt: Im Container lief der Zweig `anhalten-bei-limit` (0403205, am 06.12. eingespielt, aber nie nach `main` übernommen). Er hält die Welt an, wenn ein Anbieter-Limit erreicht ist – hier der OpenRouter-„Key limit“ – und merkt sich die Pause samt Grund. Der Zweig ist seit dem 09.12. in `main`. Pause und Fortsetzen stehen jetzt im Dienstprotokoll (`journalctl -u eden`).

12. Modellmischung mit gleichen Persönlichkeiten (Umbau-Liste). Dazu ein Prüflauf: dieselbe Welt, alle Bewohner auf
    einem Modell, einmal mit qwen und einmal mit einem ruhigeren Modell, um Modell- und Weltwirkung
    zu trennen.
13. Den OpenRouter-Schlüssel mit eigenem Gesamtlimit **über** dem Monatslimit führen, oder den 403
    „Key limit“ im Bericht als eigene Zeile ausweisen.
14. Prüfen, warum die Welt nach dem Container-Neustart am 08.12. pausiert startete; sie sollte weiterlaufen, wenn sie vorher lief.

## 8. Nach dem Test mit dem lokalen Modell (09.12.2026)

Test auf der RTX 3060 (lokales qwen, frische Welt, 20 Bewohner):

| Tempo (Tage/Std) | Morgenpläne verspätet um | Grafikkarte |
|---|---|---|
| 6 | bis 19 Spielstunden | 90 % |
| 3 | etwa 3 Stunden | 47 % |
| 2 | 2–3 Stunden | 32 % |

Um 05:00 gehen alle Planfragen gleichzeitig hinaus, die Karte arbeitet sie nacheinander ab (geschätzt 8–9 s je Plan).
Die Welt wartete um 07:00 nur `warten_s = 5` s – wer dann keinen Plan hatte, lebte nach Regeln. Für den Neustart:
`warten_s` hoch (etwa 300), Tempo 3, `max_parallel` klein, 12 Bewohner.

**Paare sofort:** In der frischen Welt entstanden direkt Paare, obwohl alle einander noch gleichgültig waren
(in der Testwoche mit OpenRouter-qwen war es umgekehrt: 12 Anträge, 12 Ablehnungen). Ursache: Das Angebot
„Partnerschaft vorschlagen“ stand jeden Morgen im Tagesplan, und wer gefragt wurde, erfuhr kaum, worauf er sich
einlässt. Statt einer festen Mindest-Zuneigung (die Welt würde über zwei Zustimmende hinweg entscheiden):
Der Vorschlag wird nur angeboten, wenn man jemanden mag (Zuneigung über 0,1 = „du magst ihn“); wer gefragt wird,
erfährt, wie er zum anderen steht, wie oft man schon miteinander gesprochen hat, und was eine Partnerschaft hier
bedeutet. Verboten wird nichts.

**Neustart-Einstellungen (09.12.2026, Entscheidungen des Nutzers):**
- Kein Leitsatz mehr (vorher „Überlebe und entwickle dich – und finde den Sinn deines Lebens.“), und der Satz
  „Du kennst alle im Dorf seit Jahren“ ist gestrichen. Das Startlager bleibt.
- 75 statt 25 Namen je Geschlecht – vorher hießen die Bewohner jeder Welt fast gleich.
- Charakter startet fast gleich (0,5 ± 0,05; vorher gewürfelt 0–1, danach unveränderlich) und entwickelt sich
  aus Taten (`charakter.py`): Fleiß aus Arbeitsstunden, Verträglichkeit aus Geben/Tauschen/Lehren gegen
  heimliches Nehmen/Einbruch, Offenheit aus der Zahl der Gesprächspartner, Risikofreude aus Einbruch und Arbeit
  trotz Krankheit. Täglich ein kleiner Schritt (0,5 %), im Vergleich mit dem Median der anderen.
  Kinder: Streuung um den Elternschnitt 0,05 statt 0,15.
- Fertigkeiten starten fast gleich (Streuung 0,05 statt 0,15, Altersbonus bleibt).
- Berufe aus Taten: Wer über etwa einen Monat überwiegend eine Arbeit macht, gilt im Dorf als Holzfäller,
  Bäuerin … (steht beim Bewohner und in dem, was das Dorf übereinander weiß). Niemand wählt ihn.
