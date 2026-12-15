"""Bericht über den Dauerbetrieb (Phase 9.5): Was ist in den letzten echten Tagen passiert?

Liest nur – geht also auch, während der Server läuft (`eden bericht`). Gezählt wird, ob die Welt
lief, was es gekostet hat (je Monat gegen das Monatslimit), welche Fehler es gab und was im Dorf
geschah – ohne Wertung.
"""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from eden.simulation import kalender
from eden.speicher import laden

ARTEN = ("geburt", "tod", "partnerschaft", "schwanger", "regel", "versammlung", "bau", "eingriff")


SCHLUESSEL_LIMIT = "Schlüssel-Limit beim Anbieter erreicht"


def _fehlerart(text: str) -> str:
    if text.startswith("Monatslimit"):
        return "Monatslimit erreicht"
    if text.startswith("Budget"):
        return "Budget erschöpft"
    # Testwoche Dez. 2026: 899 × „HTTP 403 … Key limit exceeded“ (OpenRouter-Schlüssel mit eigenem
    # Gesamtlimit) standen ununterscheidbar unter „HTTP 403“
    if "Key limit" in text or "key limit" in text:
        return SCHLUESSEL_LIMIT
    if text.startswith("HTTP 401"):
        return "Anmeldung beim Anbieter fehlt (HTTP 401)"
    if text.startswith("Stundengrenze"):
        return "Stundengrenze fürs Claude-Abo"
    if "JSON" in text:
        return "kein gültiges JSON"
    return text.split(":")[0][:60]


def erstellen(pfad: Path | str, tage: float = 7.0, jetzt: datetime | None = None) -> dict[str, Any]:
    pfad = Path(pfad)
    welt = laden(pfad)
    jetzt = jetzt or datetime.now(UTC)
    seit = (jetzt - timedelta(days=tage)).isoformat(timespec="seconds")
    with closing(sqlite3.connect(f"file:{pfad}?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        starts = [dict(z) for z in db.execute("SELECT tick, zeitpunkt, einstellungen FROM ki_laeufe ORDER BY id")]
        zeitraum = db.execute(
            "SELECT COUNT(*) AS n, COALESCE(SUM(kosten), 0) AS kosten, MIN(tick) AS von, MAX(tick) AS bis, "
            "MIN(zeitpunkt) AS erste, MAX(zeitpunkt) AS letzte FROM ki_anfragen WHERE zeitpunkt >= ?",
            (seit,)).fetchone()
        fehler = Counter(_fehlerart(z["fehler"] or "") for z in db.execute(
            "SELECT fehler FROM ki_anfragen WHERE zeitpunkt >= ? AND erfolg = 0", (seit,)))
        monate = {z["monat"]: (z["n"], z["kosten"]) for z in db.execute(
            "SELECT substr(zeitpunkt, 1, 7) AS monat, COUNT(*) AS n, COALESCE(SUM(kosten), 0) AS kosten "
            "FROM ki_anfragen GROUP BY monat ORDER BY monat")}
        von_tick = zeitraum["von"] if zeitraum["von"] is not None else welt.tick
        ereignisse = Counter(z["art"] for z in db.execute(
            "SELECT art FROM ereignisse WHERE tick >= ?", (von_tick,)) if z["art"] in ARTEN)
    einstellungen = json.loads(starts[-1]["einstellungen"]) if starts else {}
    sicherungen = sorted((pfad.parent / "sicherung").glob(f"{pfad.stem}-*.db"))
    lebend = [b for b in welt.bewohner.values() if b.lebendig]
    return {
        "welt": welt.name, "zeit": str(kalender.zeitpunkt(welt.tick, welt.ticks_pro_tag)),
        "lebend": len(lebend), "verstorben": len(welt.bewohner) - len(lebend),
        "geboren": sum(bool(b.eltern) for b in welt.bewohner.values()),
        "kinder": sum(kalender.alter(welt, b.geburtstick) < 14 for b in lebend),
        "tage": tage,
        "starts": sum(s["zeitpunkt"] >= seit for s in starts),
        "letzter_start": starts[-1]["zeitpunkt"] if starts else None,
        "anfragen": zeitraum["n"], "kosten": zeitraum["kosten"],
        "letzte_anfrage": zeitraum["letzte"],
        "simtage": (zeitraum["bis"] - zeitraum["von"]) / welt.ticks_pro_tag if zeitraum["von"] is not None else 0.0,
        "fehler": dict(fehler.most_common()),
        "monate": monate, "budget_monat": einstellungen.get("budget_monat_usd"),
        "ereignisse": dict(ereignisse),
        "sicherungen": [s.name for s in sicherungen[-3:]], "sicherungen_anzahl": len(sicherungen),
    }


def als_text(b: dict[str, Any]) -> str:
    z = [(f"{b['welt']}: {b['zeit']} · {b['lebend']} leben ({b['kinder']} Kinder), "
         f"{b['verstorben']} verstorben, {b['geboren']} im Dorf geboren"),
         f"Letzte {b['tage']:g} Tage (echte Zeit):",
         f"  Starts/Neustarts: {b['starts']} (letzter: {b['letzter_start'] or '–'})",
         (f"  Simuliert: {b['simtage']:.1f} Tage · {b['anfragen']} Anfragen · {b['kosten']:.4f} $"
         f" · letzte Anfrage: {b['letzte_anfrage'] or '–'}"),
         "  Fehler: " + (", ".join(f"{k} {n}×" for k, n in b["fehler"].items()) or "keine"),
         "  Im Dorf: " + (", ".join(f"{k} {n}" for k, n in sorted(b["ereignisse"].items())) or "nichts Besonderes")]
    if SCHLUESSEL_LIMIT in b["fehler"]:
        z.append(f"  Achtung: {b['fehler'][SCHLUESSEL_LIMIT]} Anfragen scheiterten am Gesamtlimit des API-Schlüssels "
                 "beim Anbieter (nicht am Eden-Budget) – das Limit dort über das Monatslimit setzen.")
    grenze = b["budget_monat"]
    z.append("Kosten je Monat (UTC)" + (f", Limit {grenze:.2f} $:" if grenze else ", kein Monatslimit:"))
    for monat, (n, kosten) in b["monate"].items():
        z.append(f"  {monat}: {kosten:.4f} $ · {n} Anfragen" + (" – über dem Limit!" if grenze and kosten > grenze else ""))
    z.append(f"Sicherungen: {b['sicherungen_anzahl']}" + (f", neueste: {', '.join(b['sicherungen'])}" if b["sicherungen"] else
                                                          " – keine in data/sicherung (Timer eingerichtet?)"))
    return "\n".join(z)
