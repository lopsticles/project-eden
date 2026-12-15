# Dauerbetrieb im Proxmox-Container

Ziel: Die Welt läuft rund um die Uhr in einem eigenen LXC-Container auf dem Proxmox-Host.
Zuschauen kann jedes Gerät im Heimnetz (Browser, Wandtablet), steuern nur mit Zugangsschlüssel.

Bedarf: gering – 1 Kern und 1 GB Speicher reichen. Mit KI wächst die Datenbank um rund
80 MB je Simulationsjahr (jede Anfrage wird fürs Nachspiel aufgezeichnet); bei 1 Tag je Stunde
sind das etwa 2 GB im Jahr, dazu 14 tägliche Sicherungen – 16 GB Platte sind ein guter Anfang.
Die Sprachmodelle laufen bei OpenRouter (der Container braucht dafür Internetzugang nach außen);
ein eigenes Modell im Heimnetz geht über `[anbieter.lokal]` (Ollama).

## 1. Container anlegen (auf dem Proxmox-Host)

Debian-12-Vorlage holen (Name kann abweichen):

```bash
pveam update
pveam available --section system | grep debian-12
pveam download local debian-12-standard_12.7-1_amd64.tar.zst
```

Container anlegen – **freie ID wählen** (`pct list` zeigt die belegten) und Netz an das eigene
Setup anpassen (Bridge, VLAN-Tag, feste IP oder DHCP):

```bash
pct create 150 local:vztmpl/debian-12-standard_12.7-1_amd64.tar.zst \
  --hostname eden --unprivileged 1 --features nesting=1 \
  --cores 1 --memory 1024 --swap 512 --rootfs local-lvm:16 \
  --net0 name=eth0,bridge=vmbr0,ip=dhcp \
  --onboot 1
pct start 150
pct enter 150
```

## 2. Im Container: Grundausstattung und Benutzer

```bash
apt update && apt upgrade -y
apt install -y python3 python3-venv git sqlite3
adduser --system --group --home /opt/eden --shell /bin/bash eden
```

## 3. Paket entpacken

Entpacke das Beta-Paket als Benutzer `eden` nach `/opt/eden/project-eden`. Dort muss die Datei `pyproject.toml` liegen. Die 3D-Ansicht ist enthalten.

```bash
su - eden
cd ~/project-eden
python3 -m venv .venv
.venv/bin/pip install -e ".[server]"
```

## 4. Einstellungen und Welt

Private Werte gehören in `config.local.toml` (wird nie eingecheckt), gemeinsame in `config.toml`
(Vorlage: `config.example.toml`). Für den Dauerbetrieb mit KI:

```bash
SCHLUESSEL=$(python3 -c "import secrets; print(secrets.token_urlsafe(16))")
cat > config.local.toml <<EOF
[server]
schluessel = "$SCHLUESSEL"     # Zugangsschlüssel zum Steuern im Browser

[anbieter.openrouter]
schluessel = "sk-or-…"         # OpenRouter-Schlüssel eintragen
EOF
chmod 600 config.local.toml
echo "Zugangsschlüssel: $SCHLUESSEL"   # notieren, z. B. im Passwortmanager

cat > config.toml <<'EOF'
[server]
tage_je_stunde = 1            # Starttempo: 1 Simulationstag je echter Stunde

[ki]
standard = "openrouter:qwen/qwen3.7-flash"
budget_usd = 1000.0           # Gesamtlimit der Welt
budget_monat_usd = 10.0       # höchstens so viel je Kalendermonat – danach Regeln bis zum Monatswechsel
EOF
```

Was das kostet: Mit 20 Bewohnern und Qwen 3.7 Flash rund 1,40 $ je Simulationsjahr (mit Kindern
etwas mehr). Bei 1 Tag je Stunde vergeht ein Jahr in 15 Tagen – also etwa 3 $ im Monat. Das
Monatslimit fängt Ausreißer ab; im Reiter „KI“ steht, wie viel im laufenden Monat schon weg ist.

Prüfen und Welt erschaffen:

```bash
.venv/bin/eden ki test        # eine Testfrage (kostet Bruchteile eines Cents)
.venv/bin/eden ki status      # Modell, Budget, Monatslimit
.venv/bin/eden neu            # Startwert, Name, Bewohnerzahl aus config.toml
exit   # zurück zu root
```

### Ein Bewohner über das Claude-Abo (optional)

Wer ein Claude-Abo hat, kann **einem** Bewohner Claude geben, ohne API-Kosten – über Claude Code
(`claude -p`, ohne Werkzeuge). Nicht für das ganze Dorf: Das Abo hat Nutzungsgrenzen, die auch
für die eigene Arbeit mit Claude gelten. Eden begrenzt die Anfragen deshalb fest je Stunde;
darüber hinaus handelt der Bewohner nach Regeln.

```bash
su - eden
curl -fsSL https://claude.ai/install.sh | bash   # Claude Code nach ~/.local/bin/claude
~/.local/bin/claude setup-token                  # im Browser anmelden, Token wird angezeigt
cd ~/project-eden
cat >> config.local.toml <<'EOF'

[anbieter.claude]
art = "claude-abo"
programm = "/opt/eden/.local/bin/claude"
token = "…"                    # Token aus setup-token
heim = "data/claude-heim"
max_je_stunde = 30
EOF
exit
systemctl restart eden
```

Dann im Profil des Bewohners (2D-Ansicht) als Modell `claude:haiku` eintragen – oder
`claude:sonnet`, `claude:opus`. Kosten zeigt Eden dafür mit 0 $ an, die Anfragen zählen aber
gegen die Nutzungsgrenzen des Abos.

## 5. Als Dienst einrichten

```bash
cd /opt/eden/project-eden
cp deploy/eden.service deploy/eden-sicherung.service deploy/eden-sicherung.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now eden eden-sicherung.timer
systemctl status eden
journalctl -u eden -f        # Log; Strg+C beendet nur die Anzeige
```

Dann im Browser: `http://<IP-des-Containers>:8000` – die 3D-Ansicht; für schwache Geräte (altes
Wandtablet) die 2D-Ansicht unter `/2d` oder dauerhaft mit `[server] startseite = "2d"`
(siehe [ansicht-3d.md](ansicht-3d.md)).

**Tempo:** Beim ersten Start gilt `[server] tage_je_stunde` (ohne Eintrag 1 Tag je Stunde). Was
du danach im Browser einstellst – Tempo oder Pause –, merkt sich die Welt und behält es auch nach
einem Neustart oder Update. Vorsicht mit hohen Stufen: Jede Stufe nach oben vervielfacht die
Kosten je echter Stunde (Anzeige im Reiter „KI“), das Monatslimit begrenzt sie trotzdem.

Wichtig: Läuft der Dienst, ist die Welt für `eden lauf`, `eden eingriff` und `eden neu`
gesperrt. Gesteuert wird dann über den Browser. Lesende Befehle (`eden status`,
`eden protokoll`, `eden ki status`) und `eden sichern` funktionieren weiter – als Benutzer
`eden` im Ordner `~/project-eden`.

**Nachsehen**, wie es läuft – Laufzeit, Neustarts, Kosten je Monat gegen das Limit, Fehler,
Geschehen im Dorf, Sicherungen:

```bash
su - eden -c "cd ~/project-eden && .venv/bin/eden bericht --tage 7"
```

## 6. Aktualisieren

Stoppe zuerst den Dienst mit `systemctl stop eden`. Sichere das bisherige Projektverzeichnis einschließlich data und beider Konfigurationsdateien. Entpacke die neue Version in einen frischen Ordner unter dem bisherigen Pfad. Übernimm data, config.toml und config.local.toml aus der Sicherung. Der Benutzer eden muss Eigentümer dieser Dateien sein.

```bash
su - eden -c "cd ~/project-eden && python3 -m venv .venv && .venv/bin/pip install -e '.[server]'"
systemctl start eden
journalctl -u eden -n 20
```

Beim Stoppen speichert der Server die Welt; beim Start werden ältere Welten automatisch auf das
neue Datenformat gebracht (ab Schema 6). Vor größeren Updates trotzdem erst sichern:
`su - eden -c "cd ~/project-eden && .venv/bin/eden sichern"`.

## 7. Sichern und Wiederherstellen

- **Täglich automatisch:** `eden-sicherung.timer` legt um 3:30 Uhr eine Kopie in
  `data/sicherung/` an (`eden-JJJJ-MM-TT-HHMM.db`) und behält die letzten 14. Anzeigen:
  `systemctl list-timers eden-sicherung.timer`, `ls -lh /opt/eden/project-eden/data/sicherung`.
- **Von Hand**, auch während die Welt läuft: `su - eden -c "cd ~/project-eden && .venv/bin/eden sichern"`.
- **Proxmox-Backup** (vzdump) des Containers sichert alles mit; die Datenbank übersteht das
  wie einen Stromausfall – schlimmstenfalls fehlt die letzte Stunde.
- **Wiederherstellen:**

  ```bash
  systemctl stop eden
  cd /opt/eden/project-eden/data
  mv eden.db eden-defekt.db && rm -f eden.db-wal eden.db-shm
  cp sicherung/eden-2026-12-01-0330.db eden.db && chown eden:eden eden.db
  systemctl start eden
  ```

## 8. Netz und Sicherheit

- Den Container nur im Heimnetz bzw. über WireGuard erreichbar machen – **keine
  Portweiterleitung ins Internet**.
- Zuschauen ist für alle im Netz frei, Steuern braucht den Zugangsschlüssel. Vom Container
  selbst aus geht es ohne – mit einem **Reverse Proxy** davor (z. B. für HTTPS) daher in
  `deploy/eden.service` `--schluessel-pflicht` ergänzen, sonst gälte jeder Besucher als „lokal“.
  Der Proxy muss WebSockets durchreichen (Pfad `/api/live`).
- Der Dienst läuft als eigener Benutzer ohne Rechte und darf nur in `data/` schreiben.

## Fehlersuche

| Meldung im Log | Lösung |
| --- | --- |
| `Keine Welt unter data/eden.db` | als `eden`: `.venv/bin/eden neu` |
| `… stammt von einer anderen Version` | sichern, dann `.venv/bin/eden neu --ueberschreiben` |
| `Die Welt wird gerade von … verändert` | ein zweiter Server oder `eden lauf` läuft noch: `ps aux \| grep eden` |
| Dienst startet nicht, `ReadWritePaths` | Ordner `data/` fehlt – erst `eden neu` ausführen |
| Seite lädt, aber keine Bewegung | grüner Punkt oben rechts? Sonst blockiert etwas die WebSocket-Verbindung |
