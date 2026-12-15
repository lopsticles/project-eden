# Eden selbst betreiben

Zwei Wege: auf dem **eigenen Linux-Rechner** (zum Ausprobieren und Zuschauen im Heimnetz) oder auf
einem **gemieteten Server** (läuft rund um die Uhr, von überall erreichbar). Wer einen Proxmox-Host
hat, nimmt [betrieb-proxmox.md](betrieb-proxmox.md).

Was man braucht:

- Python 3.11 oder neuer mit venv und das entpackte Beta-Paket.
- Für KI-Bewohner einen Schlüssel von [OpenRouter](https://openrouter.ai) (oder ein eigenes Modell
  über Ollama). Ohne Schlüssel leben die Bewohner nach festen Regeln – das kostet nichts.
- Kosten mit KI: rund 1,40 $ je Simulationsjahr bei 20 Bewohnern (Qwen 3.7 Flash). Bei 1 Tag je
  Stunde sind das etwa 3 $ im Monat. Ein Monatslimit (`budget_monat_usd`) begrenzt es sicher.

## A. Auf dem eigenen Linux-Rechner

```bash
 # Im übergeordneten Ordner des entpackten Pakets beginnen
cd project-eden
python3 -m venv .venv
.venv/bin/pip install -e ".[server]"
```

Einstellungen (Vorlage: `config.example.toml`) – private Werte in `config.local.toml`:

```bash
cat > config.local.toml <<'EOF'
[anbieter.openrouter]
schluessel = "sk-or-…"
EOF
chmod 600 config.local.toml

cat > config.toml <<'EOF'
[ki]
standard = "openrouter:qwen/qwen3.7-flash"   # oder "regeln" ohne KI, "test" zum Ausprobieren
budget_usd = 20.0
budget_monat_usd = 5.0
EOF

.venv/bin/eden ki test      # kurze Probe (Bruchteile eines Cents)
.venv/bin/eden neu          # Welt erschaffen
.venv/bin/eden server       # http://localhost:8000 → 3D-Ansicht; leichte 2D-Ansicht unter /2d
```

Im Heimnetz zuschauen: `eden server --host 0.0.0.0` – dann ist die Seite unter der IP des Rechners
erreichbar, und Steuern verlangt den Zugangsschlüssel, den der Server beim Start anzeigt (fest
einstellen mit `[server] schluessel` in `config.local.toml`).

Damit die Welt nach jedem Anmelden weiterläuft, als Benutzerdienst (ohne Root):

```bash
mkdir -p ~/.config/systemd/user
cat > ~/.config/systemd/user/eden.service <<EOF
[Unit]
Description=PROJECT EDEN
[Service]
WorkingDirectory=$PWD
ExecStart=$PWD/.venv/bin/eden server
TimeoutStopSec=60
Restart=on-failure
[Install]
WantedBy=default.target
EOF
systemctl --user daemon-reload
systemctl --user enable --now eden
loginctl enable-linger "$USER"   # auch ohne Anmeldung weiterlaufen lassen
```

Sichern: `.venv/bin/eden sichern` (Kopie in `data/sicherung/`, die letzten 14 bleiben).

## B. Auf einem gemieteten Server

Ein kleiner Server mit Debian 12 genügt (1 Kern, 1 GB Speicher, 20 GB Platte). Dazu ein
Domainname, der auf den Server zeigt (z. B. `eden.example.org`) – für HTTPS.

Grundsatz: **Eden selbst lauscht nur auf dem Server selbst** (127.0.0.1). Nach außen spricht nur
ein Reverse-Proxy ([Caddy](https://caddyserver.com)), der das HTTPS-Zertifikat selbst besorgt und
die Live-Verbindung (WebSocket) durchreicht.

### 1. Grundausstattung und Firewall (als root)

```bash
apt update && apt upgrade -y
apt install -y python3 python3-venv git sqlite3 caddy ufw unattended-upgrades
ufw allow OpenSSH && ufw allow 80,443/tcp && ufw enable
adduser --system --group --home /opt/eden --shell /bin/bash eden
```

SSH nur mit Schlüssel erlauben (`PasswordAuthentication no` in `/etc/ssh/sshd_config`).

### 2. Eden einrichten (als `eden`)

Wie in Teil A (entpacken nach `/opt/eden/project-eden`, `config.toml`, `config.local.toml`,
`eden neu`) – zusätzlich in `config.local.toml` einen festen Zugangsschlüssel:

```toml
[server]
schluessel = "…"   # python3 -c "import secrets; print(secrets.token_urlsafe(16))"
```

### 3. Dienst und Sicherung (als root)

```bash
cd /opt/eden/project-eden
cp deploy/eden.service deploy/eden-sicherung.service deploy/eden-sicherung.timer /etc/systemd/system/
# Nur lokal lauschen, und den Schlüssel immer verlangen (hinter dem Proxy käme sonst jeder als „lokal“):
sed -i 's|--host 0.0.0.0 --port 8000|--host 127.0.0.1 --port 8000 --schluessel-pflicht|' /etc/systemd/system/eden.service
systemctl daemon-reload
systemctl enable --now eden eden-sicherung.timer
```

### 4. HTTPS mit Caddy

Vorlage: `deploy/Caddyfile`. Den Domainnamen eintragen und übernehmen:

```bash
sed "s/eden.example.org/DEINE-DOMAIN/" deploy/Caddyfile > /etc/caddy/Caddyfile
systemctl reload caddy
```

Dann: `https://DEINE-DOMAIN`. Zuschauen kann jeder, der die Adresse kennt; Steuern und Eingriffe
nur mit Zugangsschlüssel. Soll niemand Fremdes zuschauen, in der Caddyfile `basic_auth`
einschalten (siehe Kommentar dort).

### 5. Aktualisieren und Sichern

Wie in [betrieb-proxmox.md](betrieb-proxmox.md), Abschnitte 6 und 7. Die täglichen Sicherungen
liegen auf demselben Server – ab und zu eine herunterladen:
`scp root@DEINE-DOMAIN:/opt/eden/project-eden/data/sicherung/eden-*.db .`
