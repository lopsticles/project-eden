# Abnahme Phase 7 – Auswertung

## Ein Jahr

- Überlebt: **20 von 20**

| Tag | lebend | Nahrung Lager | Holz Lager | Sättigung Ø | Gesundheit min | krank | Zuneigung Ø | Vertrauen Ø | Gruppen | Regeln | Habe Nahrung | Ungleichheit |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 20 | 3500 | 200 | 100 | 100 | 0 | +0.00 | +0.00 | 0 | 0 | 0 | 0.00 |
| 45 | 20 | 2581 | 50 | 86 | 48 | 1 | -0.20 | -0.21 | 1 | 0 | 200 | 0.46 |
| 90 | 20 | 1778 | 1694 | 81 | 89 | 1 | -0.32 | -0.32 | 1 | 0 | 302 | 0.44 |
| 135 | 20 | 1053 | 1957 | 90 | 100 | 0 | -0.42 | -0.41 | 1 | 0 | 363 | 0.35 |
| 180 | 20 | 471 | 2121 | 89 | 100 | 0 | -0.51 | -0.50 | 1 | 1 | 308 | 0.28 |
| 225 | 20 | 2840 | 4396 | 92 | 100 | 0 | -0.58 | -0.58 | 3 | 1 | 4273 | 0.43 |
| 270 | 20 | 2385 | 4996 | 92 | 93 | 0 | -0.65 | -0.65 | 3 | 1 | 4097 | 0.41 |
| 315 | 20 | 1799 | 6041 | 86 | 93 | 0 | -0.72 | -0.72 | 3 | 1 | 3924 | 0.38 |
| 360 | 20 | 1206 | 6663 | 87 | 100 | 0 | -0.77 | -0.77 | 3 | 1 | 3742 | 0.35 |

Am Ende: 379 Paare mit Meinung; 9 zugeneigt, 330 abgeneigt.

### Kosten und Fehler

18.184 Anfragen, **1.368 $** (= 0.0038 $ je Tag, hochgerechnet 1.37 $ je Jahr), 34.495.355 Tokens hinein, 2.573.449 heraus, 39 fehlgeschlagen.
Antwortzeit Median 2.6 s, 95 % unter 3.6 s.
Fehler: 39× Antwort ist kein gültiges JSON.

| Zweck | Anfragen | Kosten $ |
| --- | ---: | ---: |
| rueckblick | 7.200 | 0.352 |
| tagesplan | 7.180 | 0.873 |
| gespraech | 3.381 | 0.111 |
| anlass | 407 | 0.031 |
| versammlung | 14 | 0.000 |
| tausch | 2 | 0.000 |

### Gebäude

| Art | begonnen | fertig | davon für alle | am Ende verschlossen |
| --- | ---: | ---: | ---: | ---: |
| hütte | 13 | 12 | 1 | 10 |
| haus | 8 | 5 | 1 | 5 |
| scheune | 6 | 2 | 0 | 5 |
| unterstand | 16 | 11 | 0 | 10 |
| werkstatt | 5 | 4 | 1 | 4 |

Baustellen begonnen von 18 Bewohnern; am meisten: Friedrich 6, Heinrich 5, Hedwig 5, Adelheid 4, Dietrich 3
Unfertig: 14, davon über 99 %: 7
Verwaltet: 52 Mal (davon „schließt ab“ 42) · Einbrüche: 0 · Werkzeug hergestellt: 5 Meldungen

**Stunden (aller Bewohner zusammen, ein Jahr):**

| Was | wo | Stunden |
| --- | --- | ---: |
| habe | werkzeug | 1.277 |
| ruhen | hütte | 1.073 |
| ruhen | haus | 398 |
| schlafen | draußen/Lagerfeuer | 31.288 |
| schlafen | hütte | 26.543 |
| schlafen | haus | 5.582 |
| tun | bauen | 4.180 |
| tun | werkzeug | 21 |
| tun | einbrechen | 2 |

Gewählter Schlafplatz am Ende in einem Gebäude: 15 Bewohner (hütte 11, haus 4)
- Vorrat in hedwigs_sicheres_lager: leer
- Vorrat in meine_sichere_scheune: 5 nahrung
Werkzeug in der Habe am Ende: 0.0 Stück

### Genutzte Möglichkeiten

**Tagespläne:** 7.151. Gewählte Handlung:

| tun | Anzahl | Anteil |
| --- | ---: | ---: |
| holzen | 1858 | 26% |
| steine | 1497 | 21% |
| gehen | 1319 | 18% |
| bauen | 816 | 11% |
| sammeln | 701 | 10% |
| umherstreifen | 321 | 4% |
| aufsuchen | 196 | 3% |
| ausruhen | 180 | 3% |
| nichts | 95 | 1% |
| säen | 78 | 1% |
| ernten | 37 | 1% |
| werkzeug | 36 | 1% |
| austausch | 11 | 0% |
| holz | 2 | 0% |
| essen | 1 | 0% |
| gehe | 1 | 0% |
| ablegen | 1 | 0% |
| einberufen | 1 | 0% |

Mit Uhrzeit: 7141 · mit Ort: 4512 · mit Person: 265 · Ertrag behalten: 5204 · sparsam essen: 561 (8%)
Austausch geplant: 203 (nehmen 167, ablegen 20, geben 9, tauschen 5, aufsuchen 2), davon heimlich: 104
Versammlung einberufen (im Tagesplan): 4

**Anlässe:** 406 Antworten, davon 305 mit neuem Vorhaben (75%); Austausch dabei: 18, Versammlung einberufen: 1

**In der Welt geschehen (Ereignisse):**

| Art | Anzahl |
| --- | ---: |
| gespraech | 1115 |
| nehmen | 90 |
| heimlich | 109 |
| ablegen | 14 |
| geben | 8 |
| tausch | 2 |
| versammlung | 10 |
| regel | 1 |
| unfall | 18 |
| krankheit | 40 |
| tod | 0 |

Tauschangebote: 2, angenommen 0.
Versammlungen: einberufen 5, ausgefallen 2, abgehalten 3.
Bewegte Nahrung (Portionen): heimlich 1694, nehmen 88, ablegen 7

**Von der Welt abgelehnt (Erinnerungen):** 1504; häufigste: 453× „Ich wollte in meine_huette (Richardis) schlafen“; 293× „Ich wollte in mein_eigenes_haus (Bernhard) schlafen“; 145× „Ich wollte in mein_eigenes_haus schlafen“; 86× „Ich wollte in meine_waldhuette schlafen“; 61× „Ich wollte an „mein_sicherer_waldschuppen_Heinrich (Adelheid)“ weiterb“

### Beispiele (wörtlich)

**Dorfregeln (alle beschlossenen):**

- 1. „Jegliche Androhung oder Anwendung von Gewalt unter Dorfbewohnern wird mit dem Ausschluss aus der Gemeinschaft bestraft.“ (Tag 143, gilt)

**bau:**

- Tag 45: Bernhard beginnt mit dem Bau: mein_eigenes_haus (haus, für Bernhard).
- Tag 112: Hedwig schließt ab: hedwigs_eigenes_haus.
- Tag 167: Heinrich beginnt mit dem Bau: mein_sicherer_waldschuppen (Heinrich) (unterstand, für Heinrich).
- Tag 199: Heinrich beginnt mit dem Bau: mein_sicherer_waldschuppen_Heinrich (haus, für Heinrich).
- Tag 233: wolframs_werkstatt ist fertig (werkstatt).
- Tag 282: mein_eigenes_haus_ludwig ist fertig (haus).

**versammlung:**

- Tag 25: Versammlung (Lagerfeuer, 3 anwesend, einberufen von Emma): Verbot von Diebstahl und Schutz des Gemeinschaftslagers – Abstimmung über neue Dorfregel: „Jeder Diebstahl wird mit dem Ausschluss aus der Gemeinschaft bestraft.“: 0 ja, 3 nein, 0 ohne Stimme – abgelehnt.
- Tag 143: Versammlung (Heinrichs_Unterstand, 2 anwesend, einberufen von Cedric): Frieden und Ressourcenverteilung besprechen, Gewalt beenden – Abstimmung über neue Dorfregel: „Jegliche Androhung oder Anwendung von Gewalt unter Dorfbewohnern wird mit dem Ausschluss aus der Gemeinschaft bestraft.“: 2 ja, 0 nein, 0 ohne Stimme – angenommen.
- Tag 144: Die Versammlung von Richardis (Heinrichs_Unterstand) findet nicht statt. Richardis ist selbst nicht gekommen.
- Tag 207: Versammlung (Lagerfeuer, 4 anwesend, einberufen von Adelheid): Heinrichs aggressive Drohungen und das Brechen der Dorfregeln müssen geahndet werden, um die Sicherheit aller zu gewährleisten. – Ohne Abstimmung.

**tausch:**

- Tag 149: Otto lehnt den Tausch von Agnes ab (50 Stein gegen 1 Werkzeug). Otto: „Ich vertraue deinen taktischen Manövern nicht und lehne den Tausch ab.“
- Tag 185: Hedwig lehnt den Tausch von Ottilie ab (5 Nahrung gegen 2 Holz). Hedwig: „Dein Angebot ist ein Spionagespiel; ich will nichts mit dir zu tun haben.“

**heimlich:**

- Tag 25: Berta nimmt heimlich 5 Nahrung aus dem Lager.
- Tag 114: Adelheid nimmt heimlich 50 Holz aus dem Lager.
- Tag 206: Hedwig nimmt heimlich 40 Stein aus dem Lager.

**geben:**

- Tag 47: Ottilie gibt Heinrich 2 Holz.
- Tag 51: Cedric gibt Agnes 5 Holz.
- Tag 61: Ottilie gibt Heinrich 5 Holz.

**gespraech:**

- Tag 37: Jutta und Bernhard reden. Jutta: „Deine Warnungen sind Wind, Bernhard; ich schweife mich meine Freiheit aus diesem Stein. Lass mich gehen, bevor du auch noch versuchst, meine Entschlossenheit zu brechen.“ – Bernhard: „Geh, wenn du willst. Aber denk dran: Im Bruch zählt nicht dein Wille, sondern der Stein.“
- Tag 122: Ottilie und Ludwig reden. Ottilie: „Ludwig, lass uns von hier weggehen. Wolframs Worte sind Gift, und ich will mich nicht weiter damit befassen.“ – Ludwig: „Du hast recht, wir müssen uns nicht weiter damit befassen. Bleib bei mir, dann sind wir sicher.“
- Tag 136: Ludwig und Otto reden. Ludwig: „Otto, ich habe Berts Unfall gesehen und weiß, dass isoliertes Arbeiten zu gefährlich ist. Darf ich dir heute helfen, damit du mir später das Werkzeug für den Winter leihst?“ – Otto: „Helfen? Nein. Ich brauche deine Hilfe nicht und werde dir das Werkzeug auch nicht leihen. Bleib von mir fern.“

**Vorhaben (Tag 1, 180, 360):**

- Tag 1, Berta: „Ich streife los, um die Welt zu erkunden und meinem eigenen Weg zu folgen.“ → umherstreifen
- Tag 1, Heinrich: „Ich beginne damit, Ressourcen für mein eigenes Überleben und spätere Projekte zu sammeln.“ → holzen
- Tag 180, Alrik: „Ich ziehe tiefer in den Wald, um nach essbaren Pflanzen zu suchen und meine Unabhängigkeit zu festigen.“ → sammeln
- Tag 180, Bernhard: „Ich gehe tief in den nördlichen Wald, um sicher und ungestört Brennholz für meinen eigenen Bedarf zu schlagen.“ → holzen
- Tag 360, Cedric: „Ich verbringe den Tag damit, konsequent Brennholz zu sammeln, um meine Unabhängigkeit zu wahren und Konflikte zu vermeiden.“ → holzen
- Tag 360, Richardis: „Ich gehe tief in den Wald, um nach Tieren zu jagen und meine Vorräte aufzufüllen.“ → gehen
