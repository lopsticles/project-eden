"""Ansehen und Beobachtung (Phase 6.4) – nur Messung, keine Regel.

Alles hier liest die Welt nur; der Verlauf der Simulation bleibt unberührt.

- Ansehen eines Bewohners: was die anderen im Schnitt von ihm halten (Zuneigung, Vertrauen
  aus ihren Beziehungen, −1 bis 1) – nur wer ihn schon kennt, zählt.
- Gruppen: wer sich gegenseitig mag (beide Zuneigung > GRUPPE_AB), zusammenhängend.
- Ungleichheit: Gini-Koeffizient der eigenen Habe (0 = alle gleich, 1 = einer hat alles).
"""

from __future__ import annotations

from typing import Any

from eden.simulation.modell import Bewohner, Welt

GRUPPE_AB = 0.2  # gegenseitige Zuneigung, ab der zwei zu einer Gruppe gehören
WERT = {"nahrung": 1.0, "holz": 0.25, "stein": 0.5}  # grobe Gewichte, nur um Habe zu vergleichen


def _lebende(welt: Welt) -> list[Bewohner]:
    return sorted((b for b in welt.bewohner.values() if b.lebendig), key=lambda x: x.id)


def habe_wert(b: Bewohner) -> float:
    return round(sum(WERT.get(w, 0.0) * m for w, m in b.habe.items()), 2)


def ansehen(welt: Welt) -> dict[int, dict[str, float]]:
    """Bewohner-ID → {"zuneigung", "vertrauen", "kennen"} (Schnitt der Meinungen anderer über ihn)."""
    lebende = _lebende(welt)
    ergebnis = {}
    for b in lebende:
        meinungen = [x.beziehungen[str(b.id)] for x in lebende if x.id != b.id and str(b.id) in x.beziehungen]
        n = len(meinungen)
        ergebnis[b.id] = {
            "zuneigung": round(sum(m["zuneigung"] for m in meinungen) / n, 3) if n else 0.0,
            "vertrauen": round(sum(m["vertrauen"] for m in meinungen) / n, 3) if n else 0.0,
            "kennen": n,
        }
    return ergebnis


def gruppen(welt: Welt) -> list[list[int]]:
    """Zusammenhängende Gruppen gegenseitiger Zuneigung (mindestens zwei), größte zuerst."""
    lebende = {b.id: b for b in _lebende(welt)}

    def mag(a: Bewohner, b: int) -> bool:
        return a.beziehungen.get(str(b), {}).get("zuneigung", 0.0) > GRUPPE_AB

    nachbarn = {i: {j for j in lebende if j != i and mag(lebende[i], j) and mag(lebende[j], i)} for i in lebende}
    gesehen: set[int] = set()
    ergebnis = []
    for i in lebende:
        if i in gesehen or not nachbarn[i]:
            continue
        gruppe, offen = set(), [i]
        while offen:
            x = offen.pop()
            if x in gruppe:
                continue
            gruppe.add(x)
            offen.extend(nachbarn[x] - gruppe)
        gesehen |= gruppe
        ergebnis.append(sorted(gruppe))
    return sorted(ergebnis, key=lambda g: (-len(g), g))


def gini(werte: list[float]) -> float:
    werte = sorted(max(0.0, w) for w in werte)
    n, summe = len(werte), sum(werte)
    if n == 0 or summe <= 0:
        return 0.0
    return round(sum((2 * (i + 1) - n - 1) * w for i, w in enumerate(werte)) / (n * summe), 3)


def netz(welt: Welt) -> list[dict[str, Any]]:
    """Alle gerichteten Beziehungen zwischen Lebenden."""
    lebende = {b.id for b in _lebende(welt)}
    return [{"von": b.id, "zu": int(k), "zuneigung": r["zuneigung"], "vertrauen": r["vertrauen"]}
            for b in _lebende(welt) for k, r in sorted(b.beziehungen.items(), key=lambda kv: int(kv[0]))
            if int(k) in lebende]


def kennzahlen(welt: Welt) -> dict[str, float]:
    """Für die täglichen Messwerte."""
    lebende = _lebende(welt)
    kanten = netz(welt)
    n = len(kanten)
    from eden.simulation.versammlung import aktive_regeln  # spät: vermeidet Kreisimport

    return {
        "zuneigung": round(sum(k["zuneigung"] for k in kanten) / n, 3) if n else 0.0,
        "vertrauen": round(sum(k["vertrauen"] for k in kanten) / n, 3) if n else 0.0,
        "gruppen": len(gruppen(welt)),
        "regeln": len(aktive_regeln(welt)),
        "habe_nahrung": round(sum(b.habe.get("nahrung", 0.0) for b in lebende), 1),
        "habe_holz": round(sum(b.habe.get("holz", 0.0) for b in lebende), 1),
        "habe_stein": round(sum(b.habe.get("stein", 0.0) for b in lebende), 1),
        "ungleichheit": gini([habe_wert(b) for b in lebende]),
    }
