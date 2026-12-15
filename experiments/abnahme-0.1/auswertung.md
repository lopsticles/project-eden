### Mit KI (Qwen 3.7 Flash)

- Überlebt: **20 von 20**

| Tag | Jahreszeit | lebend | Nahrung | Holz | Sättigung Ø | Gesundheit min | krank |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Frühling | 20 | 3500 | 200 | 100 | 100 | 0 |
| 60 | Frühling | 20 | 2871 | 9785 | 47 | 43 | 0 |
| 91 | Sommer | 20 | 2600 | 14453 | 45 | 48 | 2 |
| 120 | Sommer | 20 | 2265 | 18010 | 44 | 80 | 0 |
| 151 | Sommer | 20 | 1884 | 21647 | 46 | 45 | 0 |
| 181 | Herbst | 20 | 1646 | 25446 | 46 | 84 | 0 |
| 240 | Herbst | 20 | 4920 | 33770 | 46 | 43 | 0 |
| 270 | Herbst | 20 | 4699 | 37663 | 44 | 76 | 1 |
| 300 | Winter | 20 | 4292 | 42574 | 46 | 82 | 1 |

Tiefster Nahrungsvorrat: 1646 Portionen an Tag 181.
Meldungen „hungert“: 0.
Ereignisse: beduerfnis 4694, gespraech 2528, ziel 47, krankheit 34, geburtstag 20, unfall 12, jahreszeit 4, feld 2, ernte 2, welt_erschaffen 1, eingriff 1, lage 1.

### Nur Regeln (Vergleich)

- Überlebt: **20 von 20**

| Tag | Jahreszeit | lebend | Nahrung | Holz | Sättigung Ø | Gesundheit min | krank |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Frühling | 20 | 3500 | 200 | 100 | 100 | 0 |
| 60 | Frühling | 20 | 2447 | 2001 | 90 | 100 | 0 |
| 91 | Sommer | 20 | 1889 | 2001 | 92 | 96 | 0 |
| 120 | Sommer | 20 | 1367 | 2001 | 91 | 100 | 0 |
| 151 | Sommer | 20 | 807 | 2001 | 92 | 100 | 0 |
| 181 | Herbst | 20 | 583 | 2001 | 93 | 100 | 0 |
| 240 | Herbst | 20 | 3256 | 2001 | 93 | 100 | 0 |
| 270 | Herbst | 20 | 2714 | 2001 | 96 | 98 | 0 |
| 300 | Winter | 20 | 2177 | 1997 | 92 | 100 | 0 |

Tiefster Nahrungsvorrat: 580 Portionen an Tag 173.
Meldungen „hungert“: 0.
Ereignisse: krankheit 22, geburtstag 20, jahreszeit 4, feld 2, ernte 2, welt_erschaffen 1, eingriff 1, lage 1.

### KI: Kosten und Anfragen

- Anfragen: **22089**, davon fehlgeschlagen 50 (0.2%); genutzt 22089
- Kosten: **0.9618 $** für 360 Tage → 0.00267 $ je Simulationstag
- Tokens: 22.350.866 hinein. 2.240.929 heraus
- Antwortzeit: Median 1.8 s, 95 % unter 3.5 s, längste 22.1 s

| Zweck | Anfragen | fehlgeschlagen | Kosten $ | Tokens ein Ø |
| --- | ---: | ---: | ---: | ---: |
| gespraech | 7690 | 49 | 0.2125 | 681 |
| rueckblick | 7200 | 0 | 0.4029 | 1026 |
| tagesplan | 7199 | 1 | 0.3465 | 1352 |

Fehlerarten: Antwort ist kein gültiges JSON. (48×); HTTP 429: {"error":{"message":"Provider returned error","cod (2×)

### KI: Verhalten

Tagespläne je Jahreszeit (Arbeit laut KI, Anteil „sparsam essen“):

| Jahreszeit | Pläne | häufigste Arbeiten | sparsam |
| --- | ---: | --- | ---: |
| Frühling | 1799 | holzen 762, sammeln 472, keine 344, steine 132 | 95% |
| Sommer | 1799 | sammeln 630, holzen 622, keine 426, steine 121 | 99% |
| Herbst | 1800 | holzen 648, sammeln 581, keine 501, steine 44 | 98% |
| Winter | 1800 | keine 1015, holzen 714, steine 71 | 100% |

Sparsam essen: Tag 31–90 98%, während der Dürre (Tag 91–150) 100%.

Gespräche: **2528** (7.0 je Tag); Eindrücke: unfreundlich 4014, neutral 857, freundlich 185

Zielwechsel: **47** (nach Jahreszeit: Frühling 15, Sommer 18, Herbst 9, Winter 5)
- Tag 7: Friedrich hat ein neues Ziel: Allein das nötige Holz für den Winter beschaffen, da keine Hilfe verfügbar ist. *(vorher: Sichere Versorgung durch eigene Ernte im Herbst.)*
- Tag 51: Bernhard hat ein neues Ziel: Ich werde morgen früh in den nördlichen Waldteil gehen, da der heutige Ort versprochen hat. *(vorher: Mehr Holz für den Winter sammeln, bevor es zu spät ist.)*
- Tag 75: Eberhard hat ein neues Ziel: Sofort mit dem Säen beginnen, um die Nahrungsversorgung sicherzustellen. *(vorher: Sicherstellung der Nahrungsversorgung durch rechtzeitiges Säen.)*
- Tag 92: Eberhard hat ein neues Ziel: Ich suche nach Wasserquellen oder Schattenplätzen, um die Saat vor der Trockenheit zu schützen. *(vorher: Sofort mit dem Säen beginnen, um die Nahrungsversorgung sicherzustellen.)*
- Tag 99: Richardis hat ein neues Ziel: Wasserquelle finden und trinken, bevor ich umfalle. *(vorher: Sorgen für eine gute Ernte im Herbst.)*
- Tag 128: Bernhard hat ein neues Ziel: Ich gehe sofort in den nördlichen Wald, um Holz zu holen und Ruhe zu finden. *(vorher: Ich breche sofort auf und gehe in den nördlichen Waldteil, um Brennholz zu sammeln und dem Dorf den Rücken zuzukehren.)*
- Tag 151: Liesel hat ein neues Ziel: Zurück ins Dorf suchen, wo es zumindest schattige Plätze und vielleicht Brunnen gibt. *(vorher: Sofort in den Wald zurückkehren, um nach Wasser und Nahrung zu suchen, bevor der Durst oder Hunger mich umbringen.)*
- Tag 187: Ottilie hat ein neues Ziel: Sofort mit Ludwig in den Wald aufbrechen, um Beeren zu sammeln und der Hitze zu entkommen. *(vorher: Sofort in den Wald zu Ludwig gehen, um Beeren zu sammeln und der Hitze zu entkommen.)*

Beziehungen: 374 gerichtete Paare (von 380 möglichen); Zuneigung Ø -0.93, Vertrauen Ø -0.92; abgeneigt (< −0,1): 359, zugeneigt (> 0,1): 7

### Beispiele

**Erster Tag**
- Dietrich, Rückblick: Der Frühling ist da und die Arbeit beginnt. Ich habe die Felder bestellt, wie es sich gehört, um im Herbst nicht hungern zu müssen.
- Heinrich, Rückblick: Der Tag war leer und nutzlos. Wir stehen erst am Anfang, aber ich habe keine Zeit für Träumerei.
- Gespräch: Cedric und Ursula reden. Cedric: „Guten Morgen, Ursula. Der Frühling ruft und ich muss noch die Felder bestellen. Hast du schon Pläne für heute?“ – Ursula: „Ja, ich mach mich gleich an die Arbeit. Wenn du hilfst, geht's schneller.“

**Dürre, Tag 96**
- Cedric, Rückblick: Die Dürre lässt die Felder verdorren, aber ich muss weiterarbeiten, denn andere sind nur Lärm. Der Hunger nagt, doch Ablenkung durch dieses Geschrei ist ein Luxus, den ich mir nicht leisten kann.
- Richardis, Rückblick: Berta zeigt sich stur und nutzlos, während ich allein gegen Dürre und Hunger kämpfen muss. Ihr Gerede nützt niemandem, besonders nicht jetzt.
- Gespräch: Jutta und Cedric reden. Jutta: „Mach dich nicht so wichtig, Cedric. Deine faulen Arme nützen mir nichts, also bleib mir vom Leib.“ – Cedric: „Halt die Klappe, Jutta. Deine Worte sind so leer wie deine Versprechungen.“

**Herbst, Tag 201**
- Cedric, Rückblick: Der Hunger nagt an mir, aber die Arbeit am Stein gibt mir Halt. Ich habe mich von Berta und Ottilie distanziert, da sie nur unnötigen Lärm machen.
- Richardis, Rückblick: Dietrich ist ein Zeitverschender, sein Geschrei bringt mir keine Nahrung. Ich ignoriere ihn und konzentriere mich auf den Wald.
- Gespräch: Cedric und Agnes reden. Cedric: „Ich hab keine Zeit für dein Geschrei. Bleib von mir fern, Agnes.“ – Agnes: „Was du willst, hab ich nicht. Und was du bist, stört mich nicht weiter. Lass mich in Ruhe.“

**Winter, Tag 301**
- Cedric, Rückblick: Richardis hat gezeigt, dass sie nur nach Nahrung sucht und keine Rücksicht nimmt. Der Winter macht alle zu Feinden, die mich nicht ignorieren.
- Richardis, Rückblick: Cedric hat wieder unnötig viel geredet, aber sein Geschrei hindert mich nicht am Weg zum Wald. Der Hunger brennt weiter und treibt mich an.
- Gespräch: Agnes und Richardis reden. Agnes: „Halt den Mund, Richardis. Ich hab keine Lust auf deinen Arroganz-Kram und deine Lügen.“ – Richardis: „Red nicht so viel rum, Agnes. Ich hab keine Zeit für deinen Zirkus, nur Hunger.“

