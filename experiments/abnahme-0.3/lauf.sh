#!/bin/sh
# Abnahme Phase 7: 20 KI-Bewohner, ein Jahr (360 Tage), Leitsatz Standard, Startwert 4711, keine Eingriffe
# Aufruf: ./lauf.sh   (Abbruch: kill; fortsetzen mit `eden lauf` in jahr/)
set -e
cd "$(dirname "$0")/jahr"
E="../../../.venv/bin/python -u -m eden"
$E neu --datei welt.db
$E lauf --datei welt.db --tage 360 --letzte 3
$E ki status --datei welt.db
