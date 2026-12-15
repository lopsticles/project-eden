"""Speichern und Laden einer Welt in SQLite.

Eine Datenbankdatei enthält genau eine Welt: ihren aktuellen Zustand und das vollständige
Ereignisprotokoll. Gespeichert wird in einer Transaktion – entweder alles oder nichts.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import closing
from pathlib import Path
from typing import Any, Self

from eden.simulation.gedaechtnis import ARBEITSGEDAECHTNIS
from eden.simulation.karte import Ort
from eden.simulation.modell import Bewohner, Ereignis, Erinnerung, Welt

SCHEMA_VERSION = 18
# Ab dieser Version werden ältere Welten automatisch aktualisiert statt abgelehnt.
AELTESTE_AKTUALISIERBARE_VERSION = 6
# Neue Spalten je Zielversion (Tabelle, Spalte, Definition). Neue Tabellen legt SCHEMA selbst an.
# Jede Änderung wird nur ausgeführt, wenn sie noch fehlt – Aktualisieren ist wiederholbar sicher.
NEUE_SPALTEN: dict[int, list[tuple[str, str, str]]] = {
    9: [("bewohner", "plan", "TEXT NOT NULL DEFAULT '{}'")],  # Tagesplan der KI
    10: [("bewohner", "beziehungen", "TEXT NOT NULL DEFAULT '{}'")],  # Meinung über andere
    11: [("ki_anfragen", "nr", "INTEGER NOT NULL DEFAULT 0"),  # Wiederholbarkeit (Nachspiel)
         ("ki_anfragen", "genutzt", "REAL")],
    12: [("bewohner", "habe", "TEXT NOT NULL DEFAULT '{}'")],  # eigene Habe (Phase 6.2)
    13: [("welt", "gemeinschaft", "TEXT NOT NULL DEFAULT '{}'")],  # Dorfregeln, Versammlungen (6.3)
    14: [("orte", "bau", "TEXT NOT NULL DEFAULT '{}'")],  # Gebäude (Phase 7)
    15: [("bewohner", "schlafplatz", "INTEGER")],  # gewählter Schlafplatz (7.3)
    16: [("welt", "lebensjahre", "INTEGER NOT NULL DEFAULT 1")],  # Lebensjahre je Simulationsjahr (8.1)
    17: [("bewohner", "familie", "TEXT NOT NULL DEFAULT '{}'")],  # Partnerschaft, Kinder (8.2)
    18: [("bewohner", "fertigkeiten", "TEXT NOT NULL DEFAULT '{}'")],  # Fertigkeiten (8.5)
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (
    schluessel TEXT PRIMARY KEY,
    wert       TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS welt (
    id            INTEGER PRIMARY KEY CHECK (id = 1),
    name          TEXT    NOT NULL,
    startwert     INTEGER NOT NULL,
    ticks_pro_tag INTEGER NOT NULL,
    breite        INTEGER NOT NULL,
    hoehe         INTEGER NOT NULL,
    tick          INTEGER NOT NULL,
    lage          TEXT    NOT NULL,  -- JSON: andauernde Lagen wie eine Dürre
    gemeinschaft  TEXT    NOT NULL DEFAULT '{}',  -- JSON: {"regeln": […], "versammlungen": […]}
    lebensjahre   INTEGER NOT NULL DEFAULT 1     -- Lebensjahre je Simulationsjahr (Phase 8.1)
);
CREATE TABLE IF NOT EXISTS karte (
    y     INTEGER PRIMARY KEY,
    zeile TEXT    NOT NULL   -- ein Zeichen pro Feld, siehe simulation/karte.py
);
CREATE TABLE IF NOT EXISTS orte (
    id   INTEGER PRIMARY KEY,
    art  TEXT    NOT NULL,
    name TEXT    NOT NULL,
    x      INTEGER NOT NULL,
    y      INTEGER NOT NULL,
    vorrat TEXT    NOT NULL,  -- JSON, z. B. {"nahrung": 400}
    bau    TEXT    NOT NULL DEFAULT '{}'  -- JSON, nur bei Gebäuden (siehe simulation/bauen.py)
);
CREATE TABLE IF NOT EXISTS bewohner (
    id              INTEGER PRIMARY KEY,
    name            TEXT    NOT NULL,
    geschlecht      TEXT    NOT NULL,
    geburtstick     INTEGER NOT NULL,
    x               REAL    NOT NULL,
    y               REAL    NOT NULL,
    beduerfnisse    TEXT    NOT NULL,  -- JSON
    persoenlichkeit TEXT    NOT NULL,  -- JSON
    eltern          TEXT    NOT NULL,  -- JSON-Liste von IDs
    lebendig        INTEGER NOT NULL,
    modell          TEXT,
    taetigkeit      TEXT    NOT NULL,
    ziel            INTEGER,
    konstitution    REAL    NOT NULL,
    krankheit       REAL    NOT NULL,
    letzter_unfall  INTEGER,
    todestick       INTEGER,
    todesursache    TEXT,
    plan            TEXT    NOT NULL DEFAULT '{}',  -- JSON, Tagesplan der KI
    beziehungen     TEXT    NOT NULL DEFAULT '{}',  -- JSON, Meinung über andere
    habe            TEXT    NOT NULL DEFAULT '{}',  -- JSON, eigene Habe {"nahrung": 3, …}
    schlafplatz     INTEGER,                        -- Ort-ID (Hütte/Haus) oder NULL = Lagerfeuer
    familie         TEXT    NOT NULL DEFAULT '{}',  -- JSON, Partnerschaft und Kinder (Phase 8)
    fertigkeiten    TEXT    NOT NULL DEFAULT '{}'   -- JSON, Fertigkeit je Arbeit 0–1 (Phase 8.5)
);
CREATE TABLE IF NOT EXISTS ereignisse (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    tick       INTEGER NOT NULL,
    art        TEXT    NOT NULL,
    text       TEXT    NOT NULL,
    beteiligte TEXT    NOT NULL,  -- JSON-Liste von IDs
    daten      TEXT    NOT NULL   -- JSON
);
CREATE INDEX IF NOT EXISTS ereignisse_tick ON ereignisse (tick);
CREATE TABLE IF NOT EXISTS ki_anfragen (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    tick       INTEGER,            -- Weltzeit, zu der gefragt wurde
    bewohner   INTEGER,            -- wer gefragt wurde (oder NULL)
    zweck      TEXT    NOT NULL,   -- tagesplan, gespraech, rueckblick, test …
    nr         INTEGER NOT NULL DEFAULT 0,  -- lfd. Nummer bei gleichem Zweck/Bewohner/Tick
    modell     TEXT    NOT NULL,   -- z. B. openrouter:qwen/qwen3.7-flash
    tokens_ein INTEGER NOT NULL,
    tokens_aus INTEGER NOT NULL,
    kosten     REAL    NOT NULL,   -- US-Dollar
    dauer      REAL    NOT NULL,   -- Sekunden
    erfolg     INTEGER NOT NULL,
    fehler     TEXT,
    anfrage    BLOB    NOT NULL,   -- JSON der Nachrichten, zlib-komprimiert
    antwort    TEXT,
    zeitpunkt  TEXT    NOT NULL,   -- echte Uhrzeit (ISO)
    genutzt    REAL                -- Tick, zu dem die Welt die Antwort nutzte (x.5 = beim Beenden)
);
CREATE TABLE IF NOT EXISTS ki_laeufe (  -- jeder Start mit KI-Einstellungen (fürs Nachspiel)
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    tick          INTEGER NOT NULL,
    standard      TEXT    NOT NULL,   -- Standardmodell dieses Laufs
    einstellungen TEXT    NOT NULL,   -- JSON: Abschnitt [ki] (ohne Schlüssel)
    zeitpunkt     TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS ki_anfragen_bewohner ON ki_anfragen (bewohner, tick);
CREATE TABLE IF NOT EXISTS erinnerungen (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    bewohner    INTEGER NOT NULL,
    tick        INTEGER NOT NULL,
    art         TEXT    NOT NULL,
    text        TEXT    NOT NULL,
    wichtigkeit INTEGER NOT NULL,
    beteiligte  TEXT    NOT NULL   -- JSON-Liste von IDs
);
CREATE INDEX IF NOT EXISTS erinnerungen_bewohner ON erinnerungen (bewohner, id);
CREATE TABLE IF NOT EXISTS messwerte (
    tick  INTEGER PRIMARY KEY,
    werte TEXT    NOT NULL   -- JSON, siehe simulation/messwerte.py
);
"""


class SpeicherFehler(Exception):
    pass


def _verbinden(pfad: Path | str) -> sqlite3.Connection:
    # check_same_thread=False: Im Server greifen Simulations- und Web-Thread zu – aber nie
    # gleichzeitig, denn die Laufzeit serialisiert jeden Zugriff über ihre Sperre.
    verbindung = sqlite3.connect(pfad, check_same_thread=False)
    verbindung.row_factory = sqlite3.Row
    # WAL: schnelles, absturzsicheres Schreiben für den Dauerbetrieb. Bei Stromausfall bleibt
    # die Datei heil; schlimmstenfalls fehlt der zuletzt gespeicherte Stand.
    verbindung.execute("PRAGMA journal_mode = WAL")
    verbindung.execute("PRAGMA synchronous = NORMAL")
    return verbindung


def aktualisieren(db: sqlite3.Connection, pfad: Path | str) -> None:
    """Datenbank auf die aktuelle Schemaversion bringen (oder klar ablehnen)."""
    try:
        zeile = db.execute("SELECT wert FROM meta WHERE schluessel = 'schema'").fetchone()
    except sqlite3.OperationalError:
        zeile = None
    if zeile is None:
        raise SpeicherFehler(f"{pfad} ist keine EDEN-Welt.")
    version = int(zeile["wert"])
    if version == SCHEMA_VERSION:
        return
    if version > SCHEMA_VERSION:
        raise SpeicherFehler(f"{pfad} stammt von einer neueren Version (Schema {version}). "
                             "Bitte EDEN aktualisieren.")
    if version < AELTESTE_AKTUALISIERBARE_VERSION:
        raise SpeicherFehler(
            f"{pfad} stammt von einer älteren Version (Schema {version}, jetzt {SCHEMA_VERSION}). "
            "Bitte mit 'eden neu --ueberschreiben' neu erschaffen.")
    for ziel in range(version + 1, SCHEMA_VERSION + 1):
        for tabelle, spalte, definition in NEUE_SPALTEN.get(ziel, []):
            vorhanden = {z["name"] for z in db.execute(f"PRAGMA table_info({tabelle})")}
            if vorhanden and spalte not in vorhanden:  # fehlt die Tabelle, legt SCHEMA sie ganz an
                db.execute(f"ALTER TABLE {tabelle} ADD COLUMN {spalte} {definition}")
    db.executescript(SCHEMA)  # neue Tabellen anlegen
    with db:
        db.execute("UPDATE meta SET wert = ? WHERE schluessel = 'schema'", (str(SCHEMA_VERSION),))


def _json(wert: object) -> str:
    return json.dumps(wert, ensure_ascii=False, sort_keys=True)


class Weltspeicher:
    """Hält die Datenbank einer Welt offen, damit häufiges Speichern billig bleibt.

        with Weltspeicher(pfad) as speicher:
            speicher.speichern(welt)
    """

    def __init__(self, pfad: Path | str) -> None:
        self.pfad = Path(pfad)
        self.pfad.parent.mkdir(parents=True, exist_ok=True)
        self.db = _verbinden(self.pfad)
        try:
            neu = self.db.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'meta'").fetchone() is None
            if neu:
                self.db.executescript(SCHEMA)
                with self.db:
                    self.db.execute("INSERT INTO meta VALUES ('schema', ?)", (str(SCHEMA_VERSION),))
            else:
                aktualisieren(self.db, self.pfad)
        except BaseException:
            self.db.close()
            raise

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.schliessen()

    def schliessen(self) -> None:
        self.db.close()

    def speichern(self, welt: Welt) -> None:
        """Zustand der Welt schreiben und neue Ereignisse ans Protokoll anhängen."""
        db = self.db
        with db:  # eine Transaktion: alles oder nichts
            vorhanden = db.execute("SELECT startwert FROM welt WHERE id = 1").fetchone()
            if vorhanden is not None and vorhanden["startwert"] != welt.startwert:
                raise SpeicherFehler(f"{self.pfad} enthält bereits eine andere Welt")

            db.execute(
                "INSERT OR REPLACE INTO welt (id, name, startwert, ticks_pro_tag, breite, hoehe, tick, lage, "
                "gemeinschaft, lebensjahre) VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (welt.name, welt.startwert, welt.ticks_pro_tag, welt.breite, welt.hoehe,
                 welt.tick, _json(welt.lage),
                 _json({"regeln": welt.regeln, "versammlungen": welt.versammlungen,
                        **({"aufzeichnungen": welt.aufzeichnungen} if welt.aufzeichnungen else {})}),
                 welt.lebensjahre),
            )
            # Karte und Orte ändern sich selten: nur bei Änderungen schreiben.
            karte_alt = dict(db.execute("SELECT y, zeile FROM karte").fetchall())
            if karte_alt != dict(enumerate(welt.karte)):
                db.execute("DELETE FROM karte WHERE y >= ?", (len(welt.karte),))
                db.executemany(
                    "INSERT OR REPLACE INTO karte VALUES (?, ?)",
                    [(y, z) for y, z in enumerate(welt.karte) if karte_alt.get(y) != z],
                )
            orte_neu = {o.id: (o.id, o.art, o.name, o.x, o.y, _json(o.vorrat), _json(o.bau))
                        for o in welt.orte.values()}
            orte_alt = {o["id"]: tuple(o) for o in db.execute("SELECT id, art, name, x, y, vorrat, bau FROM orte")}
            if orte_alt != orte_neu:
                db.execute("DELETE FROM orte")
                db.executemany("INSERT INTO orte (id, art, name, x, y, vorrat, bau) VALUES (?, ?, ?, ?, ?, ?, ?)",
                               list(orte_neu.values()))
            db.execute("DELETE FROM bewohner")
            db.executemany(
                "INSERT INTO bewohner (id, name, geschlecht, geburtstick, x, y, beduerfnisse, persoenlichkeit, "
                "eltern, lebendig, modell, taetigkeit, ziel, konstitution, krankheit, letzter_unfall, "
                "todestick, todesursache, plan, beziehungen, habe, schlafplatz, familie, fertigkeiten) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (b.id, b.name, b.geschlecht, b.geburtstick, b.x, b.y, _json(b.beduerfnisse),
                     _json(b.persoenlichkeit), _json(list(b.eltern)), int(b.lebendig), b.modell,
                     b.taetigkeit, b.ziel, b.konstitution, b.krankheit, b.letzter_unfall,
                     b.todestick, b.todesursache, _json(b.plan), _json(b.beziehungen), _json(b.habe),
                     b.schlafplatz, _json(b.familie), _json(b.fertigkeiten))
                    for b in welt.bewohner.values()
                ],
            )
            for ereignis in welt.neue_ereignisse:
                cursor = db.execute(
                    "INSERT INTO ereignisse (tick, art, text, beteiligte, daten) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (ereignis.tick, ereignis.art, ereignis.text,
                     _json(list(ereignis.beteiligte)), _json(ereignis.daten)),
                )
                ereignis.id = cursor.lastrowid
            db.executemany(
                "INSERT OR REPLACE INTO messwerte VALUES (?, ?)",
                [(m["tick"], _json(m)) for m in welt.neue_messwerte],
            )
            for bewohner_id, e in welt.neue_erinnerungen:
                cursor = db.execute(
                    "INSERT INTO erinnerungen (bewohner, tick, art, text, wichtigkeit, beteiligte) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (bewohner_id, e.tick, e.art, e.text, e.wichtigkeit, _json(list(e.beteiligte))),
                )
                e.id = cursor.lastrowid
        # Erst nach erfolgreichem Schreiben leeren.
        welt.neue_ereignisse.clear()
        welt.neue_messwerte.clear()
        welt.neue_erinnerungen.clear()


def speichern(welt: Welt, pfad: Path | str) -> None:
    """Einmal speichern (öffnet und schließt die Datenbank). Für Läufe: Weltspeicher."""
    with Weltspeicher(pfad) as speicher:
        speicher.speichern(welt)


def laden(pfad: Path | str) -> Welt:
    """Den gespeicherten Zustand einer Welt laden (ohne das Ereignisprotokoll)."""
    pfad = Path(pfad)
    if not pfad.is_file():
        raise SpeicherFehler(f"Keine Welt unter {pfad}")
    with closing(_verbinden(pfad)) as db:
        aktualisieren(db, pfad)
        zeile = db.execute("SELECT * FROM welt WHERE id = 1").fetchone()
        if zeile is None:
            raise SpeicherFehler(f"{pfad} enthält keine Welt")
        welt = Welt(
            name=zeile["name"], startwert=zeile["startwert"], ticks_pro_tag=zeile["ticks_pro_tag"],
            breite=zeile["breite"], hoehe=zeile["hoehe"], tick=zeile["tick"],
            lage=json.loads(zeile["lage"]), lebensjahre=zeile["lebensjahre"],
        )
        gemeinschaft = json.loads(zeile["gemeinschaft"])
        welt.regeln = gemeinschaft.get("regeln", [])
        welt.versammlungen = gemeinschaft.get("versammlungen", [])
        welt.aufzeichnungen = gemeinschaft.get("aufzeichnungen", {})
        welt.karte = [z["zeile"] for z in db.execute("SELECT zeile FROM karte ORDER BY y")]
        for o in db.execute("SELECT * FROM orte ORDER BY id"):
            welt.orte[o["id"]] = Ort(o["id"], o["art"], o["name"], o["x"], o["y"],
                                     json.loads(o["vorrat"]), json.loads(o["bau"]))
        for b in db.execute("SELECT * FROM bewohner ORDER BY id"):
            welt.bewohner[b["id"]] = Bewohner(
                id=b["id"], name=b["name"], geschlecht=b["geschlecht"],
                geburtstick=b["geburtstick"], x=b["x"], y=b["y"],
                beduerfnisse=json.loads(b["beduerfnisse"]),
                persoenlichkeit=json.loads(b["persoenlichkeit"]),
                eltern=tuple(json.loads(b["eltern"])), lebendig=bool(b["lebendig"]),
                modell=b["modell"], taetigkeit=b["taetigkeit"], ziel=b["ziel"],
                konstitution=b["konstitution"], krankheit=b["krankheit"],
                letzter_unfall=b["letzter_unfall"],
                todestick=b["todestick"], todesursache=b["todesursache"],
                plan=json.loads(b["plan"]), beziehungen=json.loads(b["beziehungen"]),
                habe=json.loads(b["habe"]), schlafplatz=b["schlafplatz"],
                familie=json.loads(b["familie"]), fertigkeiten=json.loads(b["fertigkeiten"]),
            )
        # Arbeitsgedächtnis: je Bewohner die letzten Erinnerungen (wie im laufenden Betrieb)
        for b in welt.bewohner.values():
            zeilen = db.execute(
                "SELECT * FROM erinnerungen WHERE bewohner = ? ORDER BY id DESC LIMIT ?",
                (b.id, ARBEITSGEDAECHTNIS)).fetchall()
            b.gedaechtnis = [
                Erinnerung(tick=e["tick"], art=e["art"], text=e["text"],
                           wichtigkeit=e["wichtigkeit"], beteiligte=tuple(json.loads(e["beteiligte"])),
                           id=e["id"])
                for e in reversed(zeilen)
            ]
    return welt


def ereignisse_lesen(
    pfad: Path | str,
    ab_tick: int = 0,
    grenze: int | None = None,
    *,
    art: str | Sequence[str] | None = None,
    bewohner: int | None = None,
    nach_id: int | None = None,
    letzte: int | None = None,
    vor_id: int | None = None,
) -> Iterator[Ereignis]:
    """Ereignisprotokoll in zeitlicher Reihenfolge lesen, optional gefiltert.

    art:      eine Art oder mehrere (z. B. ["krankheit", "unfall"])
    grenze:   höchstens so viele, von vorn (die ältesten)
    letzte:   höchstens so viele, von hinten (die neuesten) – Ausgabe trotzdem alt → neu
    nach_id:  nur Einträge mit größerer ID (zum Nachladen „was ist neu?“)
    vor_id:   nur Einträge mit kleinerer ID (zum Zurückblättern, mit `letzte`)
    """
    bedingungen, parameter = ["tick >= ?"], [ab_tick]
    if art is not None:
        arten = [art] if isinstance(art, str) else list(art)
        bedingungen.append(f"art IN ({', '.join('?' * len(arten))})")
        parameter.extend(arten)
    if bewohner is not None:
        bedingungen.append("EXISTS (SELECT 1 FROM json_each(beteiligte) WHERE value = ?)")
        parameter.append(bewohner)
    if nach_id is not None:
        bedingungen.append("id > ?")
        parameter.append(nach_id)
    if vor_id is not None:
        bedingungen.append("id < ?")
        parameter.append(vor_id)
    sql = f"SELECT * FROM ereignisse WHERE {' AND '.join(bedingungen)}"
    if letzte is not None:
        sql = f"SELECT * FROM ({sql} ORDER BY id DESC LIMIT ?) ORDER BY id"
        parameter.append(letzte)
    else:
        sql += " ORDER BY id"
        if grenze is not None:
            sql += " LIMIT ?"
            parameter.append(grenze)
    with closing(_verbinden(pfad)) as db:
        for e in db.execute(sql, parameter):
            yield Ereignis(
                tick=e["tick"], art=e["art"], text=e["text"],
                beteiligte=tuple(json.loads(e["beteiligte"])), daten=json.loads(e["daten"]),
                id=e["id"],
            )


def messwerte_lesen(pfad: Path | str, ab_tick: int = 0) -> list[dict[str, float]]:
    """Tägliche Messwerte ab `ab_tick`, zeitlich sortiert."""
    with closing(_verbinden(pfad)) as db:
        return [json.loads(z["werte"]) for z in
                db.execute("SELECT werte FROM messwerte WHERE tick >= ? ORDER BY tick", (ab_tick,))]


def ki_kosten_lesen(pfad: Path | str, ab_tick: int = 0, seit: str | None = None,
                    bewohner: int | None = None) -> dict[str, Any]:
    """Zusammenfassung der KI-Anfragen: insgesamt, ab `ab_tick` (Weltzeit), seit `seit`
    (echte Zeit, ISO wie in `zeitpunkt`) und je Zweck. Optional nur für einen Bewohner."""
    filter_, parameter = ("WHERE bewohner = ?", [bewohner]) if bewohner is not None else ("", [])
    summe = ("COUNT(*) AS anfragen, COALESCE(SUM(kosten), 0) AS kosten, "
             "COALESCE(SUM(1 - erfolg), 0) AS fehlgeschlagen")
    with closing(_verbinden(pfad)) as db:
        gesamt = dict(db.execute(f"SELECT {summe} FROM ki_anfragen {filter_}", parameter).fetchone())
        und = "AND" if filter_ else "WHERE"
        zeitraum = dict(db.execute(f"SELECT {summe} FROM ki_anfragen {filter_} {und} tick >= ?",
                                   [*parameter, ab_tick]).fetchone())
        echt = dict(db.execute(f"SELECT {summe} FROM ki_anfragen {filter_} {und} zeitpunkt >= ?",
                               [*parameter, seit or ""]).fetchone())
        zwecke = {z["zweck"]: {"anfragen": z["anfragen"], "kosten": z["kosten"]} for z in db.execute(
            f"SELECT zweck, COUNT(*) AS anfragen, COALESCE(SUM(kosten), 0) AS kosten "
            f"FROM ki_anfragen {filter_} GROUP BY zweck ORDER BY zweck", parameter)}
        modelle = {z["modell"]: z["anfragen"] for z in db.execute(
            f"SELECT modell, COUNT(*) AS anfragen FROM ki_anfragen {filter_} GROUP BY modell", parameter)}
    return {"gesamt": gesamt, "ab_tick": zeitraum, "seit": echt, "zwecke": zwecke, "modelle": modelle}


def ki_lauf_vermerken(pfad: Path | str, tick: int, standard: str, einstellungen: dict[str, Any]) -> None:
    """Festhalten, dass ab `tick` mit diesen KI-Einstellungen gelaufen wird (fürs Nachspiel)."""
    from datetime import UTC, datetime

    with closing(_verbinden(pfad)) as db, db:
        db.execute("INSERT INTO ki_laeufe (tick, standard, einstellungen, zeitpunkt) VALUES (?, ?, ?, ?)",
                   (tick, standard, _json(einstellungen), datetime.now(UTC).isoformat(timespec="seconds")))


def ki_laeufe_lesen(pfad: Path | str) -> list[dict[str, Any]]:
    with closing(_verbinden(pfad)) as db:
        return [{"tick": z["tick"], "standard": z["standard"],
                 "einstellungen": json.loads(z["einstellungen"])}
                for z in db.execute("SELECT * FROM ki_laeufe ORDER BY id")]


# --- Einstellungen des Servers und Sicherung (Phase 9.2) -------------------------------------


def einstellung_lesen(pfad: Path | str, schluessel: str) -> str | None:
    """Ein Wert aus der Tabelle meta (z. B. Tempo und Pause des Servers), None = nicht gesetzt."""
    with closing(_verbinden(pfad)) as db:
        zeile = db.execute("SELECT wert FROM meta WHERE schluessel = ?", (schluessel,)).fetchone()
    return None if zeile is None else str(zeile[0])


def einstellung_schreiben(pfad: Path | str, schluessel: str, wert: str) -> None:
    with closing(_verbinden(pfad)) as db, db:
        db.execute("INSERT OR REPLACE INTO meta (schluessel, wert) VALUES (?, ?)", (schluessel, wert))


def sichern(pfad: Path | str, ordner: Path | str, behalten: int = 14) -> Path:
    """Kopie der Welt in `ordner` (eden-JJJJ-MM-TT-HHMM.db) – auch während der Server läuft
    (SQLite-Online-Sicherung). Ältere Sicherungen über `behalten` hinaus werden gelöscht."""
    from datetime import datetime

    pfad, ordner = Path(pfad), Path(ordner)
    if not pfad.is_file():
        raise SpeicherFehler(f"Keine Welt unter {pfad}")
    ordner.mkdir(parents=True, exist_ok=True)
    ziel = ordner / f"{pfad.stem}-{datetime.now().strftime('%Y-%m-%d-%H%M')}.db"
    teil = ziel.with_suffix(".db.teil")
    with closing(sqlite3.connect(pfad)) as quelle, closing(sqlite3.connect(teil)) as kopie:
        quelle.backup(kopie)
    teil.replace(ziel)
    alte = sorted(ordner.glob(f"{pfad.stem}-*.db"))
    for alt in alte[:max(0, len(alte) - behalten)]:
        alt.unlink()
    return ziel
