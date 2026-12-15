#!/bin/sh
# Vergleich nach den Neutralitäts-Änderungen (094b3b7): 20 KI-Bewohner, 90 Tage, Leitsatz Standard,
# Startwert 4711, keine Eingriffe – wie die ersten 90 Tage der Abnahme 7.5 (experiments/abnahme-0.3).
# Aufruf: ./lauf.sh   (Abbruch: kill; fortsetzen mit `eden lauf` in lauf/)
set -e
cd "$(dirname "$0")/lauf"
E="../../../.venv/bin/python -u -m eden"
$E neu --datei welt.db
$E lauf --datei welt.db --tage 90 --letzte 3
$E ki status --datei welt.db
