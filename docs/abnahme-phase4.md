# Abnahme Phase 4 – KI-Bewohner (Version 0.1)

Stand: 28.11.2026 · Programmstand `d906a19` · Versuch: `experiments/abnahme-0.1/`
(Skript `ki-jahr.sh`, Auswertung `auswertung.py`, vollständige Zahlen in `auswertung.md`)

## Versuch

- 20 Bewohner, ein ganzes Jahr (360 Tage), gleicher Startwert für beide Läufe.
- Dürre ab Tag 91 (60 Tage, Stärke 70 %), wie zwischen zwei `eden lauf` eingegriffen.
- **Mit KI:** alle 20 denken mit Qwen 3.7 Flash über OpenRouter (Tagesplan, Gespräche, Rückblick), Höchsttempo.
- **Vergleich:** dieselbe Welt nur mit Regeln (`standard = "regeln"`).

## Ergebnis

| | Mit KI | Nur Regeln |
| --- | ---: | ---: |
| Überlebt | **20 von 20** | 20 von 20 |
| Tiefster Nahrungsvorrat | 1646 (Tag 181) | 580 (Tag 173) |
| Nahrung an Tag 300 | 4292 | 2177 |
| Holz an Tag 300 | 42 574 | 1997 |
| Sättigung Ø (ab Tag 60) | 44–47 | 90–96 |
| Gesundheit min (Stichtage) | 43–84 | 96–100 |
| Erkrankungen | 34 | 22 |
| Unfälle | 12 | 0 |

**Kosten:** 0,96 $ für das Jahr = **0,0027 $ je Simulationstag** (Budget 5 $).
22 089 Anfragen, 22,4 Mio. Tokens hinein, 2,2 Mio. heraus. 50 fehlgeschlagen (0,2 %: 48× kein gültiges JSON, 2× HTTP 429) –
die Welt lief dann nach Regeln weiter. Antwortzeit Median 1,8 s, 95 % unter 3,5 s. Dauer: 1 h 47 min (≈ 18 s je Tag).

| Zweck | Anfragen | Kosten $ |
| --- | ---: | ---: |
| Tagesplan | 7199 | 0,35 |
| Rückblick | 7200 | 0,40 |
| Gespräche (3 Anfragen je Gespräch) | 7690 | 0,21 |

**Wiederholbarkeit:** `eden nachspielen` spielt das ganze Jahr aus den gespeicherten Antworten nach –
alle 22 089 Antworten genutzt, 0 Abweichungen, Endzustand **identisch** mit dem Original; Dauer 2 min 52 s, Kosten 0 $.

## Beobachtungen

**Die KI-Bewohner wirtschaften vorsichtig.** In 95–100 % der Tagespläne essen sie sparsam, auch lange vor der Dürre.
Das Lager bleibt dadurch voller als im Regel-Dorf, aber alle sind dauerhaft halb hungrig (Sättigung ≈ 45).
Im Winter planen sie meist keine Arbeit (1015 von 1800 Plänen), sonst holzen und sammeln sie.
Holz schlagen sie weit mehr als nötig (42 000 statt 2000) – die Regeln hören bei genug Vorrat auf, die KI nicht.

**Die KI reagiert auf die Lage.** Ziele wechseln mit der Jahreszeit (47 Zielwechsel), in der Dürre geht es um
Wasser, Schatten und Saat („Wasserquelle finden und trinken, bevor ich umfalle“).

**Das Dorf wird feindselig – das ist der wichtigste Befund.** Von 5056 Eindrücken aus 2528 Gesprächen sind
4014 unfreundlich und nur 185 freundlich. Schon im ersten Monat überwiegt „unfreundlich“, danach bleibt es bei
etwa 85 %. Am Jahresende mögen sich fast alle nicht (Zuneigung Ø −0,93, 359 von 374 Paaren abgeneigt).
Gespräche klingen zuletzt so: „Halt den Mund, Richardis. Ich hab keine Lust auf deinen Arroganz-Kram.“

Ursache ist eine sich selbst verstärkende Schleife:
1. Sparsam essen → ständiger Hunger. Der Hunger steht in fast jedem Rückblick („Der Hunger nagt …“).
2. Die Rückblicke deuten den Tag negativ („ich schufte allein, die anderen sind faul“) und fließen als wichtige
   Erinnerungen in die nächsten Gespräche ein.
3. Die Gesprächspartner kommen mit „du kannst sie nicht leiden“ in den Prompt – das Modell spielt das aus.
4. Die Schritte sind asymmetrisch (Vertrauen +0,1 / −0,2, im Rückblick +0,05 / −0,1): Abneigung baut sich doppelt
   so schnell auf wie Zuneigung und erreicht schnell −1.

Das ist kein Fehler im Ablauf. Eden ist ein offenes Experiment: Was die Bewohner aus ihrer Lage machen, wird
nicht vorab gesteuert – auch ein feindseliges Dorf ist ein gültiges Ergebnis.

Zu prüfen bleibt nur, ob die Regeln selbst neutral sind. Punkt 4 ist eine Vorgabe des Programms, nicht der
Bewohner: Abneigung wiegt dort doppelt so schwer wie Zuneigung. Solche eingebauten Schieflagen werden
entfernt; das Verhalten der Bewohner wird nicht korrigiert.

## Bewertung

- [x] 20 Bewohner ein Jahr mit KI: läuft stabil, niemand stirbt, Ausfälle des Modells werden aufgefangen.
- [x] Kosten gemessen: 0,96 $ je Jahr und Dorf, gut planbar.
- [x] Wiederholbar ohne Kosten.

Phase 4 ist damit abgenommen → **Version 0.1.0**.

## Nächste Schritte (Vorschlag)

1. Neutralität der Regeln: Beziehungsschritte symmetrisch (gleich groß nach oben wie nach unten).
2. Prompts auf Vorgaben prüfen, die eine Richtung nahelegen (z. B. die Auswahl „sparsam“ beim Essen,
   Fragen nach Meinungen über Andere) – nicht um Verhalten zu lenken, sondern damit das Programm keines vorgibt.
