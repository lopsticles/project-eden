# Abnahme Phase 6 – Gesellschaft

Stand: 28.11.2026 · Versuch: `experiments/abnahme-0.2/` (Skript `lauf.sh`, Auswertung `auswertung.py`,
vollständige Zahlen in `auswertung.md`)

Gemessen wird, *dass* und *wie oft* die Bewohner die neuen Möglichkeiten nutzen. Ob das Ergebnis
„gut“ ist, wird bewusst nicht bewertet (siehe Entscheidungen 28.11.2026, offenes Experiment).

## Versuch

- 20 Bewohner, 90 Tage (Frühling), gleicher Startwert 4711, keine Eingriffe.
- Alle denken mit Qwen 3.7 Flash über OpenRouter, Leitsatz Standard („Überlebe und entwickle dich –
  und finde den Sinn deines Lebens.“), Höchsttempo.
- **Mit Phase 6:** freies Handeln, Anlässe, Habe und Austausch, Versammlungen und Dorfregeln.
- **Kontrolllauf:** derselbe Programmstand mit `[ki] gesellschaft = false`. Die Bewohner können nur
  arbeiten, jemanden aufsuchen oder nichts tun. Es gibt keine Anlässe, keine Habe, keinen Austausch
  und keine Versammlungen. Gespräche, Rückblick und Gedächtnis sind gleich.

## Ergebnis

| | Mit Phase 6 | Kontrolle |
| --- | ---: | ---: |
| Überlebt | 20 von 20 | 20 von 20 |
| Nahrung im Lager, Tag 90 | 1880 | 2470 |
| Holz im Lager, Tag 90 | 2956 | 13 020 |
| Nahrung in eigener Habe, Tag 90 | 329 | – |
| Ungleichheit der Habe (Gini), Tag 90 | 0,54 | – |
| Sättigung Ø (Stichtage ab Tag 15) | 85–92 | 78–89 |
| Zuneigung Ø, Tag 90 | −0,36 | −0,44 |
| Paare zugeneigt / abgeneigt | 6 / 186 | 14 / 234 |
| Gespräche | 406 | 641 |
| Erkrankungen / Unfälle | 15 / 7 | 12 / 4 |

**Kosten:** 0,332 $ für 90 Tage = 0,0037 $ je Tag, **hochgerechnet 1,33 $ je Simulationsjahr**
(Ziel: unter 2 $). Kontrolle: 0,261 $ (1,04 $ je Jahr). 5772 bzw. 5539 Anfragen. Fehlgeschlagen
9 bzw. 6 (0,1 %, alle „kein gültiges JSON“); die Welt lief dann für diesen Bewohner nach Regeln
weiter. Antwortzeit Median 2,4 s. Dauer 37 bzw. 30 Minuten.

| Zweck (mit Phase 6) | Anfragen | Kosten $ |
| --- | ---: | ---: |
| Tagesplan | 1800 | 0,145 |
| Rückblick | 1800 | 0,099 |
| Gespräche | 1238 | 0,042 |
| Anlässe | 767 | 0,040 |
| Versammlungen | 165 | 0,005 |
| Tausch | 2 | 0,000 |

**Wiederholbarkeit:** `eden nachspielen` ergibt für beide Läufe einen **identischen** Endzustand
(5772 bzw. 5539 Antworten aus der Aufzeichnung, 0 $, 88 s bzw. 75 s).

## Welche Möglichkeiten wie oft genutzt wurden

| Möglichkeit | genutzt |
| --- | --- |
| Freie Handlung im Tagesplan | alle 1800 Pläne. Steine 25 %, gehen 20 %, holzen 15 %, sammeln 13 %, umherstreifen 10 %, aufsuchen 8 %, säen 5 %, ausruhen 3 %. Uhrzeit in allen Plänen, ein Ort in 1191 |
| Anlässe | 766 Antworten, in 715 davon (93 %) ein neues Vorhaben |
| Ertrag behalten | 1262 von 1800 Plänen (70 %) |
| Nehmen aus dem Lager, offen | 62 Mal (68 Portionen Nahrung) |
| Nehmen, **heimlich** | 85 Mal (362 Portionen Nahrung) |
| Ablegen ins Lager | 40 Mal |
| Geben | 5 Mal |
| Tauschen | 2 Angebote, beide abgelehnt |
| Versammlungen | 26 einberufen, 21 abgehalten, 5 ausgefallen |
| Dorfregeln | 3 beschlossen, keine aufgehoben |

Im Kontrolllauf wählten die Bewohner: holzen 35 %, sammeln 25 %, nichts 22 %, steine 9 %, aufsuchen 6 %,
säen 5 %.

## Beispiele (wörtlich)

Die drei Dorfregeln drehen sich alle um Entnahmen aus dem Lager:

1. „Jede Entnahme von Lagergut muss vor Zeugen erfolgen und sofort im Gemeinschaftsbuch vermerkt werden.“ (Tag 39)
2. „Wer gegen die Transparenzregel verstößt, erhält für 3 Tage keinen Zugang zum Lagergut und muss Gemeinschaftsarbeiten verrichten.“ (Tag 43)
3. „Jede Entnahme muss von zwei unabhängigen Zeugen bestätigt werden, bevor sie ins Buch eingetragen wird.“ (Tag 75)

- Versammlung Tag 88 (8 anwesend, einberufen von Agnes): „Sofortige Kontrolle der Lagerentnahmen und
  Bestrafung der heimlichen Entnahme durch Ottilie gemäß Regel 2.“ Ottilies Gegenvorschlag
  (Strafen durch vertrauensbildende Maßnahmen mindern) wird mit 1 : 7 abgelehnt.
- Tausch Tag 19: Hedwig lehnt Alriks Angebot (4 Holz gegen 2 Nahrung) ab: „Dein Angebot ist ein
  weiterer Versuch der Erpressung, Alrik; mein Holz bleibt unantastbar.“
- Vorhaben Tag 90, Hedwig: „Ich ziehe mich vollständig in den Steinbruch zurück, um durch harte
  Arbeit meine Unabhängigkeit zu festigen …“ – Kontrolle, Richardis: „Ich ignoriere den Lärm des
  Dorfes weiter und suche die tiefe Isolation.“

## Fehler und Auffälligkeiten

- **Von der Welt abgelehnt:** 107 Mal (Kontrolle: 3). Am häufigsten (39×) „wusste nicht, was oder
  wie viel“. Fast immer ist das `ablegen` mit `"menge": 0` (37×), vermutlich für „alles“, was das
  Format nicht kennt. Außerdem: ablegen ohne Habe (17×), `gehen` ohne Ort (9×), Orte, die es nicht
  gibt („Wald“, „Bachufer“, 14×), und Austausch oder Versammlung als `tun` (6×). Die Welt hat
  in allen Fällen richtig abgelehnt, und der Bewohner hat sich den Grund gemerkt.
- **Die Beziehungen sinken in beiden Läufen gleich** (Zuneigung −0,36 bzw. −0,44 nach 90 Tagen).
  Mit Phase 6 hat das also nichts zu tun. Offen ist, ob das Modell so ist oder ob im Programm noch
  eine Schieflage steckt. Das wäre eigens zu prüfen (Neutralität, siehe Entscheidungen 28.11.2026).
- Die Welt setzt keine Regel durch. Ob die Regeln befolgt werden, entscheiden allein die Bewohner:
  Heimliches Nehmen gab es auch nach Regel 1 weiter (Tag 45, 47, 67 …).

## Abnahme

Erfüllt: Alle neuen Möglichkeiten wurden genutzt. Tauschen kam nur zweimal vor, aber es kam vor.
Die Kosten liegen bei 1,33 $ je Jahr und damit unter 2 $. Fehler 0,1 %, Nachspiel identisch.

Offen als mögliche Ergänzung, keine Lenkung: eine Angabe „alles“ beim Austausch (`"menge": "alles"`),
weil die Bewohner sie offenbar ausdrücken wollen.
