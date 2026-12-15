# Projekt Eden 1.0 Beta 1

[Alle Downloads](https://github.com/lopsticles/project-eden/releases/tag/v1.0.0-beta.1) · Entpacke die ZIP-Datei vollständig in einen eigenen, beschreibbaren Ordner. Alle drei Beta-Pakete enthalten die 2D- und 3D-Browseransicht. Die automatisch erzeugten Quellcode-Archive enthalten keinen 3D-Export.

## Windows

Lade **Eden-1.0-beta.1-Windows.zip** oder **Eden-1.0-beta.1-Windows-mit-3D-Programm.zip** herunter und öffne nach dem Entpacken **Eden.exe**. Lass das Terminal während der Simulation geöffnet. Python und Git sind in beiden Fällen nicht erforderlich. Die Beta ist nicht digital signiert.

## Linux

Lade **Eden-1.0-beta.1.zip** herunter. Die erste Installation braucht Python ab 3.11 und Internet. Auf Debian oder Ubuntu brauchst du python3 und python3-venv. Öffne ein Terminal im entpackten Ordner und führe `sh start-linux.sh` aus.

## Die erste Welt

1. Wähle im Browser eine neue Welt und gib ihr einen Namen.
2. Wähle für den ersten Test **Regeln**. Das funktioniert ohne Konto und ohne API-Kosten.
3. Starte die Welt. Öffne die 2D-Ansicht unter `/2d` oder die 3D-Ansicht unter `/3d/`. Die 3D-Ansicht benötigt WebGL 2.
4. Zum Beenden drücke im Terminal Strg+C. Beim nächsten Start kannst du die gespeicherte Welt fortsetzen.

Für Sprachmodelle siehe [Modelle einbinden](docs/modelle-einbinden.md). Externe Anbieter können Kosten verursachen.

## Eigener Server

Für den Dauerbetrieb siehe [Linux-Server](docs/betrieb-selbst.md) oder [Proxmox](docs/betrieb-proxmox.md). Der Startbildschirm ist für den lokalen Rechner gedacht. Verwende für einen öffentlich erreichbaren Dienst die Anleitung mit Zugangsschlüssel und HTTPS.

Vor einem Update den Dienst stoppen und den Ordner data sowie config.toml und config.local.toml sichern. Diese Dateien können private Daten enthalten. Entpacke Updates in einen neuen Ordner und übernimm nur die gesicherten Daten und Einstellungen.
