# Projekt Eden 1.0 Beta 1

Entpacke die ZIP-Datei vollständig in einen eigenen, beschreibbaren Ordner. Das Paket enthält die 2D- und 3D-Browseransicht. Für die erste Installation brauchst du Internet und Python ab 3.11.

## Windows

Installiere Python mit dem Python-Launcher für Windows. Öffne im entpackten Ordner per Doppelklick **Start-Windows.cmd**. Lass das Terminal während der Simulation geöffnet. Falls der Browser nicht aufgeht, öffne die im Terminal angezeigte Adresse.

## Linux

Auf Debian oder Ubuntu brauchst du python3 und python3-venv. Öffne ein Terminal im entpackten Ordner und führe `sh start-linux.sh` aus.

## Die erste Welt

1. Wähle im Browser eine neue Welt und gib ihr einen Namen.
2. Wähle für den ersten Test **Regeln**. Das funktioniert ohne Konto und ohne API-Kosten.
3. Starte die Welt. Öffne die 2D-Ansicht unter `/2d` oder die 3D-Ansicht unter `/3d/`. Die 3D-Ansicht benötigt WebGL 2.
4. Zum Beenden drücke im Terminal Strg+C. Beim nächsten Start kannst du die gespeicherte Welt fortsetzen.

Für Sprachmodelle siehe [Modelle einbinden](docs/modelle-einbinden.md). Externe Anbieter können Kosten verursachen.

## Eigener Server

Für den Dauerbetrieb siehe [Linux-Server](docs/betrieb-selbst.md) oder [Proxmox](docs/betrieb-proxmox.md). Der Startbildschirm ist für den lokalen Rechner gedacht. Verwende für einen öffentlich erreichbaren Dienst die Anleitung mit Zugangsschlüssel und HTTPS.

Vor einem Update den Dienst stoppen und den Ordner data sowie config.toml und config.local.toml sichern. Diese Dateien können private Daten enthalten. Entpacke Updates in einen neuen Ordner und übernimm nur die gesicherten Daten und Einstellungen.
