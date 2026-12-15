# Abnahme Phase 9 – eine Woche Dauerbetrieb

Stand: Lauf 01.–08.12.2026 ausgewertet am 08.12.2026.

Die Welt läuft im Proxmox-Container nach [betrieb-proxmox.md](betrieb-proxmox.md) mit KI,
1 Simulationstag je Stunde und Monatslimit. Nach sieben Tagen ohne Eingriff im Container:

```bash
su - eden -c "cd ~/project-eden && .venv/bin/eden bericht --tage 7"
systemctl list-timers eden-sicherung.timer
journalctl -u eden --since "7 days ago" -p warning
```

## Erfüllt, wenn

| Punkt | erwartet |
| --- | --- |
| Starts/Neustarts | 1 (nur geplante Neustarts nach Updates dazu) |
| Simuliert | ≈ 168 Tage bei 1 Tag je Stunde (weniger nur, wenn pausiert war) |
| Letzte Anfrage | wenige Minuten alt |
| Kosten im Monat | unter `budget_monat_usd`; ist das Limit erreicht, stehen „Monatslimit erreicht“-Fehler im Bericht, und die Welt lief nach Regeln weiter |
| Fehler | sonst nur vereinzelt „kein gültiges JSON“ (bisher 0,2–0,5 %) |
| Sicherungen | 7 Stück in `data/sicherung/` |
| Log | keine Fehlermeldungen des Dienstes |
| Ansicht | Browser zeigt die laufende Welt, Steuern nur mit Schlüssel |

Gemessen wird wie in den anderen Abnahmen, *dass* es läuft und was es kostet – was die Bewohner
tun, wird nicht bewertet. Danach: Version 1.0, und das eigentliche Experiment läuft.

## Ergebnis

| Punkt | gemessen | |
| --- | --- | --- |
| Starts/Neustarts | 22 (Updates, Tempo-Wechsel, Container-Neustart 08.12. 17:58) | Abweichung, geplant bzw. erklärbar |
| Simuliert | 592 Tage (Tempo 6 → 1 → 3 Tage/h) | mehr als geplant, gewollt |
| Letzte Anfrage | 08.12. 22:27 UTC | erfüllt |
| Kosten im Monat | 2,51 $ von 10 $ | erfüllt |
| Fehler | 899× HTTP 403 (Gesamtlimit des OpenRouter-Schlüssels, 05.12. 16–22 UTC), 106× Claude-Stundengrenze, 45× HTTP 401 beim Anlaufen, 88× kein JSON (0,4 %) | teilweise – Welt lief nach Regeln weiter |
| Sicherungen | 7 | erfüllt |
| Log | keine Dienst-Fehler; nach Container-Neustart startete die Welt pausiert | zu prüfen |
| Ansicht | 2D und 3D im Browser | erfüllt |

Technisch hat der Dauerbetrieb gehalten. Was in der Welt geschah (Hungersnot ab Tag 474, 14 Tote,
keine Gemeinschaft) und welche Schieflagen der Welt dahinterstehen: [analyse-testwoche.md](analyse-testwoche.md).
