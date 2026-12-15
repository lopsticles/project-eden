#!/bin/sh
# Abnahme Phase 6: 20 KI-Bewohner, 90 Tage, Leitsatz Standard – mit und ohne die Möglichkeiten aus Phase 6
# Aufruf: ./lauf.sh gesellschaft|kontrolle
set -e
cd "$(dirname "$0")/$1"
E="../../../.venv/bin/python -m eden"
$E neu --datei welt.db --ueberschreiben
$E lauf --datei welt.db --tage 90 --letzte 3
$E ki status --datei welt.db
