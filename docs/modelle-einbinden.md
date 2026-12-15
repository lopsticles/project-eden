# Modelle einbinden – wer denkt für die Bewohner?

Jeder Bewohner kann von einem Sprachmodell („KI“) gesteuert werden: Es plant seinen Tag, führt
Gespräche, blickt abends zurück. Ohne Modell leben die Bewohner nach festen Regeln.

Es gibt drei Wege. Du kannst sie mischen und jedem Bewohner in seinem Profil ein eigenes Modell geben.

| Weg | Kostet | Braucht | Gut für |
| --- | --- | --- | --- |
| **Ohne KI** | nichts | nichts | Ausprobieren, sofort startklar |
| **Lokal** (Ollama oder LM Studio) | nichts (Strom) | einen PC mit Grafikkarte, ab 8 GB Grafikspeicher | Dauerbetrieb ohne laufende Kosten |
| **OpenRouter** (im Internet) | wenige Cent bis Euro je Tag, je nach Modell und Tempo | ein Konto mit etwas Guthaben | ohne eigene Grafikkarte, viele Modelle zur Auswahl |

Dazu kommt das **Rückfallmodell**: Ist das Modell gerade besetzt, nicht erreichbar oder am Limit,
antwortet für diese eine Entscheidung das Rückfallmodell. Typisch: lokal als Hauptmodell, OpenRouter als
Rückfall – dann läuft die Welt auch weiter, wenn der PC die Grafikkarte gerade für etwas anderes braucht.

> **Am einfachsten geht alles über die Startseite** (`eden start`): Dort wählst du den Weg, Eden
> sucht lokale Modelle selbst, ein Knopf prüft, ob das Modell antwortet, und die Einstellungen
> werden gespeichert. Die Abschnitte unten erklären, was dahintersteckt – und wie man es von Hand in
> den beiden Einstellungsdateien im Eden-Ordner einträgt: **`config.toml`** (allgemein) und
> **`config.local.toml`** (Geheimes wie Schlüssel – diese Datei gibst du nie weiter).
> Vorlage mit allen Einstellungen: `config.example.toml`.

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
   budget_monat_usd = 10.0                       # höchstens so viel je Monat, danach Regeln
   ```

Eden kennt die Preise von OpenRouter und hört rechtzeitig auf, bevor ein Limit überschritten wird.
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
