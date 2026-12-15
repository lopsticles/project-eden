# Abnahme Phase 8 – Generationen

Stand: 29.11.2026 · Versuch: `experiments/abnahme-0.5/` (Skript `testlauf.py`, Zahlen in `ergebnis.md`)

Auf Wunsch des Nutzers ohne Kosten: 20 Bewohner mit dem **Test-Modell** statt echter KI. Das
Test-Modell schlägt eine Partnerschaft vor, sobald es keine hat, wünscht sich ein Kind, sobald es
angeboten wird, wählt Namen und lehrt. Geprüft wird also, ob die Mechanik über lange Zeit trägt –
nicht, was echte KI-Bewohner daraus machen. Das zeigt der Dauerbetrieb (Phase 9).

## Versuch

Startwert 4711, 4 Lebensjahre je Simulationsjahr, 3 Jahre (1080 Tage), keine Eingriffe, danach
`eden nachspielen`. Laufzeit rund 21 Minuten.

## Ergebnis

- **Partnerschaften:** 17 eingegangen.
- **Kinder:** 55 Schwangerschaften, 52 Geburten. Am Ende leben 71 Bewohner, davon 52 Kinder
  (0–11 Lebensjahre), alle gesund und versorgt; 1 Todesfall (Startbewohner).
- **Aufwachsen:** 29 Kinder sind 6 oder älter und denken mit KI (Tagesplan, Gespräche, Rückblick,
  Anlässe). Keine Ablehnung „noch zu jung“ mehr – Kindern wird nur angeboten, was sie dürfen.
- **Fertigkeiten:** 46 Fertigkeiten der Startbewohner sind durch Übung gewachsen.
- **Namen:** unter den Lebenden alle verschieden.
- **Nachspiel:** identisch.

## Fehler, gefunden und behoben

- Im ersten Durchlauf trugen Kinder den Namen eines Lebenden (zweimal „Emma“), sobald die Liste
  aufgebraucht war. Jetzt eigene Kindernamen, danach Ordnungszahl („Emma II“).
- Kinder bekamen Holzen, Steinbruch und Bauen angeboten und dann abgelehnt (1053 Mal „noch zu jung“
  im Gedächtnis). Jetzt fehlen diese Arbeiten in ihrem Angebot.
- Das Nachspiel des ersten Durchlaufs wich ab, weil das Skript eine alte Nachspiel-Datei nicht
  gelöscht hatte (der neue Lauf wurde angehängt) – ein Fehler im Skript, nicht in Eden.

## Abnahme

Erfüllt für die Mechanik. Was echte KI-Bewohner mit Partnerschaft, Kindern und Lehren tun, ist
offen und wird im Dauerbetrieb beobachtet – ohne Wertung.
