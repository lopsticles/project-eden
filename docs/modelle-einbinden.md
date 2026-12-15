# Modelle einbinden – wer denkt für die Bewohner?

Jeder Bewohner kann von einem Sprachmodell („KI“) gesteuert werden: Es plant seinen Tag, führt
Gespräche, blickt abends zurück. Ohne Modell leben die Bewohner nach festen Regeln.

## Erste Einrichtung im Browser

1. Starte **Eden.exe** oder unter Linux `sh start-linux.sh`. Wenn die Welt bereits über den Launcher läuft, öffne `/start/` an der Eden-Adresse und wähle **Anhalten und neu wählen**. Wähle die vorhandene Welt zum Fortsetzen.
2. Unter **Wer denkt für die Bewohner?** entscheidest du, wie Eden das Standardmodell erreicht. Mit **Ohne KI** kannst du die Welt sofort ausprobieren.
3. Richte einen der unten beschriebenen Anbieter ein. Klicke bei einem KI-Modell auf **Modell testen**. Dabei schickt Eden eine Anfrage an das Modell. Bei einem kostenpflichtigen Anbieter kann bereits diese Anfrage Geld kosten.
4. Wähle unter **Wenn das Modell ausfällt** bei Bedarf ein Rückfallmodell. Starte zum Ausprobieren mit einem Simulationstag pro Stunde und klicke auf **Welt starten**.

### Lokal auf deinem PC oder einem anderen Rechner

- **Ollama** – installiere Ollama und lade z. B. mit `ollama pull qwen3:8b` ein Modell. Mit `ollama list` siehst du die installierten Modellnamen.
- **LM Studio** – lade das gewünschte Modell und starte unter **Developer** den lokalen Server.
- Wähle in Eden **Auf diesem PC → Erneut suchen** und im Feld **Modell** den passenden Eintrag. Bleibt die Liste leer, prüfe, ob der Modellserver läuft und das Modell geladen ist.
- **Eden läuft auf Proxmox, das Modell auf deinem PC?** Öffne **Modell läuft auf einem anderen Rechner?** und trage die vom Eden-Server erreichbare Adresse ein, etwa `192.168.1.20:11434` für Ollama oder `192.168.1.20:1234` für LM Studio. Ersetze die Beispiel-IP durch die Adresse deines PCs. Klicke auf **Suchen** und wähle das Modell. `localhost` bezeichnet hier den Rechner, auf dem Eden läuft.

### Über das Internet mit OpenRouter

1. Erstelle unter [OpenRouter Keys](https://openrouter.ai/keys) einen Schlüssel und prüfe dein Guthaben.
2. Klicke auf **Über das Internet**. Kopiere den Schlüssel ausschließlich ins Feld **Schlüssel**.
3. Kopiere aus dem [Modellkatalog](https://openrouter.ai/models) die ID des gewünschten Modells ins Feld **Modell**, zum Beispiel `qwen/qwen3.7-flash`, sofern verfügbar. Auf der Startseite ergänzt Eden das Präfix `openrouter:` selbst.
4. Trage unter **Höchstens je Monat (US-Dollar)** beispielsweise `5` ein. **0 schaltet das Monatslimit aus.** Prüfe zusätzlich die Kosten beim Anbieter. Bei „Preis unbekannt“ wähle ein Modell, dessen Preis Eden kennt.

### Einzelnen Bewohnern andere Modelle geben

Öffne die **2D-Ansicht** unter `/2d`, wähle den Bewohner und öffne **Sprachmodell**. Gib hier die vollständige Kennung **mit Präfix** ein. Klicke auf **Übernehmen**. Die Auswahl gilt ab der nächsten Anfrage. Falls Eden einen Zugangsschlüssel verlangt, verwende den Steuerschlüssel des Eden-Servers.

| Eingabe im Profil | Wirkung |
| --- | --- |
| `lokal:qwen3:8b` | Nutzt das Modell qwen3:8b auf dem eingerichteten lokalen Server. |
| `openrouter:qwen/qwen3.7-flash` | Nutzt die angegebene Modell-ID mit dem gespeicherten OpenRouter-Schlüssel. |
| `claude:haiku` | Nutzt den separat eingerichteten Claude-Anbieter. |
| Feld leeren und **Übernehmen** | Folgt wieder dem Standardmodell der Welt. |

**Beispiel für ein gemischtes Dorf.** Wähle Ollama als Hauptmodell und OpenRouter als Rückfallmodell. Hinterlege dafür den Schlüssel und das Monatslimit. Nach dem Start gibst du nur einem Bewohner die gewünschte OpenRouter-Kennung. Die übrigen verwenden weiter das lokale Modell. Bei einem Ausfall des lokalen Modells können auch ihre Anfragen über den kostenpflichtigen Rückfall laufen.

## Claude und ChatGPT auf einem eigenen Linux-Server

Diese beiden Wege setzen eine separat eingerichtete Kommandozeilenanwendung voraus. Die drei Kacheln der Startseite bieten dafür keine eigene Anmeldung. Konfiguriere den Anbieter im Eden-Ordner in `config.local.toml`. Ergänze einen vorhandenen Abschnitt, statt ihn doppelt anzulegen. Halte diese Datei und die Anmeldedaten privat.

**Claude** – folge der [Einrichtung für Claude Code](betrieb-proxmox.md) und verwende danach z. B. `claude:haiku` im Bewohnerprofil.

**ChatGPT über Codex** – installiere die Codex-CLI auf dem Eden-Rechner. Führe im Projektordner als Benutzer des Eden-Dienstes folgende Befehle aus und melde dich mit ChatGPT an.

```bash
command -v codex
mkdir -p data/codex-heim
chmod 700 data/codex-heim
CODEX_HOME="$PWD/data/codex-heim" codex login
CODEX_HOME="$PWD/data/codex-heim" codex login status
```

Setze in `config.local.toml` bei `programm` den vollständigen Pfad aus `command -v codex` ein. Eden erwartet im eingestellten Verzeichnis eine Datei `auth.json`. Prüfe, ob sie vorhanden ist, ohne ihren Inhalt zu teilen.

```toml
[anbieter.codex]
art = "codex-abo"
programm = "/usr/local/bin/codex"
heim = "data/codex-heim"
max_je_stunde = 30
```

Starte Eden neu. Bei einem systemd-Dienst nutze dafür `sudo systemctl restart eden`. Trage im Profil `codex:MODELL-ID` ein und ersetze `MODELL-ID` durch den exakten Modellnamen aus deiner Codex-Auswahl. Die Abos haben eigene Nutzungsgrenzen. Das OpenRouter-Monatslimit regelt diese Anfragen nicht.

## Manuelle Einrichtung für den Serverbetrieb

Wer Eden direkt mit `eden server` betreibt, trägt die Einstellungen im Projektordner in `config.toml` und geheime Werte in `config.local.toml` ein. Die folgenden Beispiele zeigen die jeweiligen Abschnitte.

## 1. Ohne KI

Nichts zu tun – so startet jede neue Welt. In `config.toml`:

```toml
[ki]
standard = "regeln"
```

## 2. Lokal mit Ollama oder LM Studio

**Ollama** (am einfachsten):

1. Von [ollama.com](https://ollama.com) herunterladen und installieren.
2. Ein Modell laden – im Startmenü „Eingabeaufforderung“ öffnen und eintippen, z. B.:
   `ollama pull qwen3:8b`
3. In `config.toml`:

   ```toml
   [ki]
   standard = "lokal:qwen3:8b"     # "lokal:" + der Name aus Schritt 2
   ```

Ollama läuft dann im Hintergrund; Eden findet es von selbst unter `http://localhost:11434`.

**LM Studio** (mit Fenster zum Aussuchen der Modelle):

1. Von [lmstudio.ai](https://lmstudio.ai) installieren, ein Modell herunterladen.
2. Links „Developer“ → Server starten (Standard: Port 1234).
3. In `config.toml`:

   ```toml
   [ki]
   standard = "lokal:name-des-modells"   # so, wie LM Studio es anzeigt

   [anbieter.lokal]
   art = "ollama"                          # heißt so, gilt für jeden lokalen Server
   adresse = "http://localhost:1234/v1"
   ```

**Läuft das Modell auf einem anderen Rechner** im Heimnetz, steht dort statt `localhost` dessen
Adresse, z. B. `http://192.168.1.20:11434/v1`. Verlangt der Server ein Kennwort, kommt es als
`schluessel = "…"` unter `[anbieter.lokal]` in **`config.local.toml`**.

**Welches Modell für welche Grafikkarte?** Die Bewohner müssen in kurzer Zeit sauber aufgebaute
Antworten (JSON) liefern – sehr kleine Modelle scheitern daran oft. Grobe Richtwerte:

| Grafikspeicher | Modellgröße | Hinweis |
| --- | --- | --- |
| unter 8 GB | – | lieber OpenRouter oder ohne KI |
| 8 GB | 7–8 Milliarden Parameter („7B“, „8B“), 4-Bit | reicht für eine kleine Welt (bis ~8 Bewohner) |
| 12 GB | bis ~14B, oder „Mixture-of-Experts“-Modelle wie 30B-A3B in starker Kompression | erprobt: RTX 3060 mit qwen 35B-A3B, 12 Bewohner, Tempo 3 Tage/Stunde, ~10 s je Tagesplan |
| 16 GB und mehr | 14–32B | mehr Bewohner oder höheres Tempo |

**Tempo und Bewohnerzahl:** Eine Grafikkarte beantwortet die Fragen nacheinander. Jeden Morgen
planen alle Bewohner gleichzeitig ihren Tag; die Welt wartet, bis die Pläne da sind. Wird es zäh,
helfen weniger Bewohner oder ein langsameres Tempo. Erprobt mit 12 Bewohnern: 3 Simulationstage je
Stunde (Grafikkarte etwa halb ausgelastet); 6 Tage je Stunde waren zu viel.

```toml
[ki]
max_parallel = 3     # so viele Fragen gleichzeitig – bei einer Grafikkarte klein halten
warten_s = 300       # so lange wartet die Welt morgens höchstens auf die Pläne (Sekunden)
```

## 3. OpenRouter

1. Auf [openrouter.ai](https://openrouter.ai) ein Konto anlegen und etwas Guthaben aufladen
   (5–10 $ reichen für den Anfang).
2. Unter „Keys“ einen Schlüssel erzeugen. Tipp: dem Schlüssel dort ein eigenes Limit geben.
3. In **`config.local.toml`** (geheim!):

   ```toml
   [anbieter.openrouter]
   schluessel = "sk-or-…"
   ```

4. In `config.toml`:

   ```toml
   [ki]
   standard = "openrouter:qwen/qwen3.7-flash"   # günstig und erprobt
   budget_monat_usd = 10.0                       # Monatslimit in US-Dollar
   ```

Eden berechnet die Kosten anhand der bekannten Preise. Prüfe zusätzlich das Limit des Schlüssels bei OpenRouter.
Was es bisher gekostet hat, steht im Reiter **KI**.

## 4. Rückfallmodell

```toml
[ki]
standard = "lokal:qwen3:8b"
rueckfall = "openrouter:qwen/qwen3.7-flash"   # braucht den OpenRouter-Schlüssel aus Abschnitt 3
```

Springt ein, wenn das Hauptmodell besetzt ist, nicht antwortet (nach zwei Wiederholungen) oder sein
Limit erreicht hat (z. B. Schlüssel ungültig oder Guthaben leer) – dann hält die Welt nicht an. Ohne
Rückfallmodell lebt der Betroffene für diese eine Entscheidung nach Regeln. Im Reiter **KI** steht,
wie oft es eingesprungen ist.

Umgekehrt geht es auch: OpenRouter als Hauptmodell und ein lokales Modell als kostenloser Rückfall.

## 5. Für Fortgeschrittene

- **Ein Modell je Bewohner:** im Profil des Bewohners auswählen – so lassen sich Modelle im selben
  Dorf vergleichen.
- **Claude über das Claude-Abo** und **beliebige OpenAI-kompatible Dienste**: siehe die
  Abschnitte `[anbieter.claude]` und `[anbieter.meiner]` in `config.example.toml`.
- **Ausweichmodell nur für einen Anbieter:** `ausweich = "…"` unter `[anbieter.lokal]` – hat Vorrang
  vor dem allgemeinen Rückfallmodell.
- **Prüfen, ob ein Modell antwortet:** `eden ki test --modell lokal:qwen3:8b`.
