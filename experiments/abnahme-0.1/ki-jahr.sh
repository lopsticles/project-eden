#!/bin/sh
# Abnahme Phase 4: 20 KI-Bewohner, ein Jahr, Dürre ab Tag 91 (60 Tage, 70 %)
set -e
E="../../.venv/bin/python -m eden"
$E neu --datei ki.db --ueberschreiben
$E lauf --datei ki.db --tage 90 --letzte 3
$E eingriff duerre --datei ki.db --tage 60 --staerke 0.7
$E lauf --datei ki.db --tage 270 --letzte 3
$E ki status --datei ki.db
