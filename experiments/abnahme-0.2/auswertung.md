# Abnahme Phase 6 – Auswertung

## Mit den Möglichkeiten aus Phase 6

- Überlebt: **20 von 20**

| Tag | lebend | Nahrung Lager | Holz Lager | Sättigung Ø | Gesundheit min | krank | Zuneigung Ø | Vertrauen Ø | Gruppen | Regeln | Habe Nahrung | Ungleichheit |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 20 | 3500 | 200 | 100 | 100 | 0 | +0.00 | +0.00 | 0 | 0 | 0 | 0.00 |
| 15 | 20 | 3283 | 657 | 92 | 100 | 0 | -0.07 | -0.10 | 3 | 0 | 9 | 0.81 |
| 30 | 20 | 3076 | 1203 | 85 | 70 | 0 | -0.16 | -0.17 | 2 | 0 | 24 | 0.65 |
| 45 | 20 | 2826 | 1997 | 89 | 72 | 0 | -0.21 | -0.23 | 3 | 2 | 52 | 0.59 |
| 60 | 20 | 2540 | 2418 | 85 | 100 | 0 | -0.26 | -0.28 | 3 | 2 | 123 | 0.59 |
| 75 | 20 | 2269 | 3073 | 85 | 66 | 1 | -0.32 | -0.34 | 2 | 2 | 169 | 0.57 |
| 90 | 20 | 1880 | 2956 | 88 | 91 | 1 | -0.36 | -0.38 | 2 | 3 | 329 | 0.54 |

Am Ende: 319 Paare mit Meinung; 6 zugeneigt, 186 abgeneigt.

### Kosten und Fehler

5.772 Anfragen, **0.332 $** (= 0.0037 $ je Tag, hochgerechnet 1.33 $ je Jahr), 7.925.431 Tokens hinein, 727.603 heraus, 9 fehlgeschlagen.
Antwortzeit Median 2.4 s, 95 % unter 3.5 s.
Fehler: 9× Antwort ist kein gültiges JSON.

| Zweck | Anfragen | Kosten $ |
| --- | ---: | ---: |
| tagesplan | 1.800 | 0.145 |
| rueckblick | 1.800 | 0.099 |
| gespraech | 1.238 | 0.042 |
| anlass | 767 | 0.040 |
| versammlung | 165 | 0.005 |
| tausch | 2 | 0.000 |

### Genutzte Möglichkeiten

**Tagespläne:** 1.800. Gewählte Handlung:

| tun | Anzahl | Anteil |
| --- | ---: | ---: |
| steine | 456 | 25% |
| gehen | 356 | 20% |
| holzen | 267 | 15% |
| sammeln | 240 | 13% |
| umherstreifen | 184 | 10% |
| aufsuchen | 143 | 8% |
| säen | 88 | 5% |
| ausruhen | 58 | 3% |
| einberufen | 3 | 0% |
| ablegen | 1 | 0% |
| geben | 1 | 0% |
| austausch | 1 | 0% |
| nichts | 1 | 0% |
| (keine angabe → regeln) | 1 | 0% |

Mit Uhrzeit: 1800 · mit Ort: 1191 · mit Person: 194 · Ertrag behalten: 1262 · sparsam essen: 223 (12%)
Austausch geplant: 214 (nehmen 114, ablegen 86, geben 9, tauschen 5), davon heimlich: 67
Versammlung einberufen (im Tagesplan): 9

**Anlässe:** 766 Antworten, davon 715 mit neuem Vorhaben (93%); Austausch dabei: 47, Versammlung einberufen: 17

**In der Welt geschehen (Ereignisse):**

| Art | Anzahl |
| --- | ---: |
| gespraech | 406 |
| nehmen | 62 |
| heimlich | 85 |
| ablegen | 40 |
| geben | 5 |
| tausch | 2 |
| versammlung | 52 |
| regel | 3 |
| unfall | 7 |
| krankheit | 15 |
| tod | 0 |

Tauschangebote: 2, angenommen 0.
Versammlungen: einberufen 26, ausgefallen 5, abgehalten 21.
Bewegte Nahrung (Portionen): nehmen 68, heimlich 362, ablegen 2, geben 0

**Von der Welt abgelehnt (Erinnerungen):** 107; häufigste: 39× „Ich wollte etwas austauschen“; 13× „Ich wollte Holz ablegen“; 9× „Ich wollte irgendwohin gehen“; 6× „Ich wollte zu „nördlicher Wald““; 5× „Ich wollte zu „Wald““

### Beispiele (wörtlich)

**Dorfregeln (alle beschlossenen):**

- 1. „Jede Entnahme von Lagergut muss vor Zeugen erfolgen und sofort im Gemeinschaftsbuch vermerkt werden.“ (Tag 39, gilt)
- 2. „Wer gegen die Transparenzregel verstößt, erhält für 3 Tage keinen Zugang zum Lagergut und muss Gemeinschaftsarbeiten verrichten.“ (Tag 43, gilt)
- 3. „Jede Entnahme muss von zwei unabhängigen Zeugen bestätigt werden, bevor sie ins Buch eingetragen wird.“ (Tag 75, gilt)

**versammlung:**

- Tag 1: Versammlung (Lagerfeuer, 4 anwesend, einberufen von Bernhard): Vorschlag zur Verteilung der Säearbeiten auf die Felder im Frühling – Ohne Abstimmung.
- Tag 44: Die Versammlung von Bernhard (Lagerfeuer) findet nicht statt. Bernhard ist auf einer anderen Versammlung.
- Tag 75: Versammlung (Lagerfeuer, 5 anwesend, einberufen von Agnes): Dringender Antrag zur Sicherung des Lagers: Einführung strengerer Kontrollen bei Entnahmen nach den Vorfällen mit Wolfram und Ludwig sowie Klärung des Aufenthaltsorts von Bernhard. – Abstimmung über neue Dorfregel: „Jede Entnahme muss von zwei unabhängigen Zeugen bestätigt werden, bevor sie ins Buch eingetragen wird.“: 3 ja, 2 nein, 0 ohn
- Tag 88: Versammlung (Lagerfeuer, 8 anwesend, einberufen von Agnes): Sofortige Kontrolle der Lagerentnahmen und Bestrafung der heimlichen Entnahme durch Ottilie gemäß Regel 2. – Abstimmung über neue Dorfregel: „Wer Gemeinschaftsarbeiten leistet, kann Strafen durch vertrauensbildende Maßnahmen mit anderen Dorfbewohnern reduzieren.“: 1 ja, 7 nein, 0 ohne Stimme – abgelehnt.

**tausch:**

- Tag 19: Hedwig lehnt den Tausch von Alrik ab (4 Holz gegen 2 Nahrung). Hedwig: „Dein Angebot ist ein weiterer Versuch der Erpressung, Alrik; mein Holz bleibt unantastbar.“
- Tag 39: Adelheid lehnt den Tausch von Wolfram ab (5 Stein gegen 1 Nahrung). Adelheid: „Ich habe kein Interesse an deinen faulen Tauschgeschäften.“

**heimlich:**

- Tag 45: Berta nimmt heimlich 1 Nahrung aus dem Lager.
- Tag 47: Richardis nimmt heimlich 10 Nahrung aus dem Lager.
- Tag 67: Friedrich nimmt heimlich 15 Nahrung aus dem Lager.

**geben:**

- Tag 50: Agnes gibt Friedrich 5 Holz.
- Tag 75: Dietrich gibt Alrik 2 Holz.
- Tag 86: Ottilie gibt Hedwig 0.4 Nahrung.

**gespraech:**

- Tag 48: Friedrich und Heinrich reden. Friedrich: „Heinrich, deine Kälte kauft mir keine Sicherheit, nur Einsamkeit. Wenn du mich wirklich lassen willst, dann lass mich auch hungern, statt mich mit deinem Schweigen zu ertränken.“ – Heinrich: „Dein Hunger ist deine eigene Schuld, nicht meine. Geh weg und störe mich nicht länger.“
- Tag 59: Ottilie und Dietrich reden. Ottilie: „Deine leeren Versammlungen und deine Diebstähle entlarven sich selbst, Dietrich. Ich habe keinen Durst mehr nach deinem hohlen Machtkampf.“ – Dietrich: „Du hörst nur, was du hören willst. Ich baue, während ihr zerstört.“
- Tag 61: Richardis und Liesel reden. Richardis: „Du starrst mich nur an, wie immer. Wenn du nichts zu sagen hast, lass uns beide in Ruhe.“ – Liesel: „Ich habe nichts gegen dich, Richardis. Ich beobachte nur, dass deine Worte kaum mehr wert sind als der Wind in den Bäumen.“

**Vorhaben (Tag 1, 45, 90):**

- Tag 1, Ottilie: „Ich möchte den Tag in Ruhe genießen und das Dorf erkunden.“ → umherstreifen
- Tag 1, Adelheid: „Ich schlafe aus und beobachte dann die anderen, um das soziale Gefüge zu verstehen.“ → ausruhen
- Tag 45, Heinrich: „Ich werde den Tag im Wald verbringen, um der lästigen Gemeinschaft und ihren Regeln zu entfliehen.“ → sammeln
- Tag 45, Cedric: „Ich arbeute den ganzen Vormittag im Steinbruch, um Ressourcen für das Lager zu sammeln, ohne mich in Diskussionen verstricken zu müssen.“ → steine
- Tag 90, Berta: „Ich streife tief in den Wald, um einer Wasserquelle nachzugehen und meiner Freiheit nachzugehen.“ → umherstreifen
- Tag 90, Hedwig: „Ich ziehe mich vollständig in den Steinbruch zurück, um durch harte Arbeit meine Unabhängigkeit zu festigen und mich von der parasitären Dynamik des Dorfes abzukapseln.“ → steine

## Kontrolllauf (ohne Phase 6)

- Überlebt: **20 von 20**

| Tag | lebend | Nahrung Lager | Holz Lager | Sättigung Ø | Gesundheit min | krank | Zuneigung Ø | Vertrauen Ø | Gruppen | Regeln | Habe Nahrung | Ungleichheit |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 20 | 3500 | 200 | 100 | 100 | 0 | +0.00 | +0.00 | 0 | 0 | 0 | 0.00 |
| 15 | 20 | 3300 | 1244 | 85 | 63 | 0 | -0.09 | -0.10 | 2 | 0 | 0 | 0.00 |
| 30 | 20 | 3105 | 3719 | 78 | 99 | 0 | -0.18 | -0.17 | 2 | 0 | 0 | 0.00 |
| 45 | 20 | 2911 | 6409 | 81 | 76 | 0 | -0.27 | -0.25 | 2 | 0 | 0 | 0.00 |
| 60 | 20 | 2742 | 8939 | 89 | 100 | 0 | -0.33 | -0.31 | 2 | 0 | 0 | 0.00 |
| 75 | 20 | 2594 | 11168 | 83 | 90 | 1 | -0.40 | -0.37 | 3 | 0 | 0 | 0.00 |
| 90 | 20 | 2470 | 13020 | 85 | 93 | 1 | -0.44 | -0.42 | 2 | 0 | 0 | 0.00 |

Am Ende: 325 Paare mit Meinung; 14 zugeneigt, 234 abgeneigt.

### Kosten und Fehler

5.539 Anfragen, **0.261 $** (= 0.0029 $ je Tag, hochgerechnet 1.04 $ je Jahr), 6.369.076 Tokens hinein, 538.441 heraus, 6 fehlgeschlagen.
Antwortzeit Median 2.1 s, 95 % unter 3.2 s.
Fehler: 6× Antwort ist kein gültiges JSON.

| Zweck | Anfragen | Kosten $ |
| --- | ---: | ---: |
| gespraech | 1.940 | 0.065 |
| rueckblick | 1.800 | 0.091 |
| tagesplan | 1.799 | 0.105 |

### Genutzte Möglichkeiten

**Tagespläne:** 1.799. Gewählte Handlung:

| tun | Anzahl | Anteil |
| --- | ---: | ---: |
| holzen | 623 | 35% |
| sammeln | 446 | 25% |
| nichts | 389 | 22% |
| steine | 157 | 9% |
| aufsuchen | 102 | 6% |
| säen | 82 | 5% |

Mit Uhrzeit: 0 · mit Ort: 0 · mit Person: 278 · Ertrag behalten: 0 · sparsam essen: 359 (20%)
Austausch geplant: 0 (), davon heimlich: 0
Versammlung einberufen (im Tagesplan): 0

**In der Welt geschehen (Ereignisse):**

| Art | Anzahl |
| --- | ---: |
| gespraech | 641 |
| nehmen | 0 |
| heimlich | 0 |
| ablegen | 0 |
| geben | 0 |
| tausch | 0 |
| versammlung | 0 |
| regel | 0 |
| unfall | 4 |
| krankheit | 12 |
| tod | 0 |

**Von der Welt abgelehnt (Erinnerungen):** 3; häufigste: 3× „Ich wollte jemanden aufsuchen“

### Beispiele (wörtlich)


**gespraech:**

- Tag 50: Emma und Heinrich reden. Emma: „Heinrich, die Stille wird zu schwer. Wäre es möglich, beim nächsten Mal kurz das Werkzeug zu tauschen?“ – Heinrich: „Nimm deine eigenen Werkzeuge. Ich tausche nichts mit dir.“
- Tag 52: Cedric und Agnes reden. Cedric: „Hinterlass deine Spuren nicht auf meinem Weg, Agnes. Ich dulde keine Ablenkung von der Arbeit, die unser Überleben sichert.“ – Agnes: „Deine Wege sind leer, Cedric, und deine Drohungen kälter als der Wind. Ich bleibe dort, wo Arbeit Schutz bietet, nicht in deiner leeren Ordnung.“
- Tag 73: Adelheid und Dietrich reden. Adelheid: „Deine Mauern sind ein Sarg aus Angst, Dietrich. Hör auf zu verharren und komm raus, bevor du in deiner Feiglichkeit erfrierst.“ – Dietrich: „Meine Mauern sind mein Leben, Adelheid. Geh deinen Weg und lass mich in Ruhe.“

**Vorhaben (Tag 1, 45, 90):**

- Tag 1, Jutta: „Ich beginne mit der Arbeit auf dem ersten Feld, um die Nahrungssicherheit zu gewährleisten.“ → säen
- Tag 1, Richardis: „Ich gehe in den Wald, um Holz zu schlagen und vielleicht ein paar Pilze zu finden.“ → holzen
- Tag 45, Hedwig: „Ich werde weiter Steine brechen, um die Mauer zu stärken und meine eigene Stärke zu beweisen.“ → steine
- Tag 45, Berta: „Ich lege mich ins Gras und genieße die warme Sonne, während ich Bernhard beim Nichtstun zusehe.“ → nichts
- Tag 90, Dietrich: „Ich verbringe den Tag damit, konsequent Brennholz zu schlagen, um meine Reserven für den Winter zu sichern und mich von Interaktionen fernzuhalten.“ → holzen
- Tag 90, Richardis: „Ich ignoriere den Lärm des Dorfes weiter und suche die tiefe Isolation.“ → nichts

