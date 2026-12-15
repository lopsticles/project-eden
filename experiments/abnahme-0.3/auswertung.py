"""Auswertung der Abnahme Phase 7: ein Jahr mit 20 KI-Bewohnern, was gebaut und wie es genutzt wurde.

    ../../.venv/bin/python auswertung.py jahr/welt.db > auswertung.md

Die Nutzung wird beim Nachspielen Stunde für Stunde mitgezählt (Programmstand wie im Lauf, 200798d).
Gezählt wird, *dass* und *wie oft* – nicht, ob es „gut“ war.
"""

import json
import sqlite3
import statistics
import sys
import tempfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, "../..")
from eden.gateway.anbieter import json_aus_text
from eden.nachspiel import nachspielen
from eden.simulation import bauen, gesellschaft
from eden.simulation.schleife import Simulation
from eden.speicher import laden

STICHTAGE = (1, 45, 90, 135, 180, 225, 270, 315, 360)
TAGE = 360


def db_(pfad):
    db = sqlite3.connect(pfad)
    db.row_factory = sqlite3.Row
    return db


def tag(tick):
    return tick // 24 + 1


def antworten(db, zweck):
    for z in db.execute("SELECT tick, bewohner, antwort FROM ki_anfragen WHERE zweck=? AND erfolg=1", (zweck,)):
        d = json_aus_text(z["antwort"] or "")
        if isinstance(d, dict):
            yield z, d


def zahl(n):
    return f"{n:,}".replace(",", ".")


def kopf(name, db, welt):
    z = [f"## {name}\n"]
    bew = list(db.execute("SELECT * FROM bewohner"))
    tote = [b for b in bew if not b["lebendig"]]
    z.append(f"- Überlebt: **{len(bew) - len(tote)} von {len(bew)}**")
    for b in tote:
        z.append(f"  - {b['name']} † Tag {tag(b['todestick'])}: {b['todesursache']}")
    mess = {tag(m["tick"]): json.loads(m["werte"]) for m in db.execute("SELECT * FROM messwerte")}
    z.append("\n| Tag | lebend | Nahrung Lager | Holz Lager | Sättigung Ø | Gesundheit min | krank | Zuneigung Ø | Vertrauen Ø | Gruppen | Regeln | Habe Nahrung | Ungleichheit |")
    z.append("| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for t in STICHTAGE:
        if m := mess.get(t):
            z.append(f"| {t} | {m['lebend']:.0f} | {m['nahrung']:.0f} | {m['holz']:.0f} | {m['saettigung']:.0f} | "
                     f"{m['gesundheit_min']:.0f} | {m['kranke']:.0f} | {m.get('zuneigung', 0):+.2f} | "
                     f"{m.get('vertrauen', 0):+.2f} | {m.get('gruppen', 0):.0f} | {m.get('regeln', 0):.0f} | "
                     f"{m.get('habe_nahrung', 0):.0f} | {m.get('ungleichheit', 0):.2f} |")
    kanten = gesellschaft.netz(welt)
    if kanten:
        z.append(f"\nAm Ende: {len(kanten)} Paare mit Meinung; "
                 f"{sum(k['zuneigung'] > 0.2 for k in kanten)} zugeneigt, "
                 f"{sum(k['zuneigung'] < -0.2 for k in kanten)} abgeneigt.")
    return z


def kosten(db):
    z = ["\n### Kosten und Fehler\n"]
    gesamt = db.execute("SELECT count(*) n, sum(kosten) k, sum(tokens_ein) ein, sum(tokens_aus) aus, "
                        "sum(1-erfolg) f FROM ki_anfragen").fetchone()
    z.append(f"{zahl(gesamt['n'])} Anfragen, **{gesamt['k']:.3f} $** "
             f"(= {gesamt['k'] / TAGE:.4f} $ je Tag, hochgerechnet {gesamt['k'] / TAGE * 360:.2f} $ je Jahr), "
             f"{zahl(gesamt['ein'])} Tokens hinein, {zahl(gesamt['aus'])} heraus, {gesamt['f']} fehlgeschlagen.")
    dauern = sorted(r[0] for r in db.execute("SELECT dauer FROM ki_anfragen WHERE erfolg=1"))
    if dauern:
        z.append(f"Antwortzeit Median {statistics.median(dauern):.1f} s, 95 % unter "
                 f"{dauern[int(len(dauern) * 0.95)]:.1f} s.")
    fehler = Counter((r[0] or "")[:60] for r in db.execute("SELECT fehler FROM ki_anfragen WHERE erfolg=0"))
    if fehler:
        z.append("Fehler: " + "; ".join(f"{n}× {f}" for f, n in fehler.most_common(5)))
    z.append("\n| Zweck | Anfragen | Kosten $ |\n| --- | ---: | ---: |")
    for r in db.execute("SELECT zweck, count(*) n, sum(kosten) k FROM ki_anfragen GROUP BY zweck ORDER BY n DESC"):
        z.append(f"| {r['zweck']} | {zahl(r['n'])} | {r['k']:.3f} |")
    return z


def nutzung(db):
    z = ["\n### Genutzte Möglichkeiten\n"]
    plaene = list(antworten(db, "tagesplan"))
    tun = Counter(str(d.get("tun") or "(keine Angabe → Regeln)").lower() for _, d in plaene)
    z.append(f"**Tagespläne:** {zahl(len(plaene))}. Gewählte Handlung:\n")
    z.append("| tun | Anzahl | Anteil |\n| --- | ---: | ---: |")
    for t, n in tun.most_common():
        z.append(f"| {t} | {n} | {n / len(plaene):.0%} |")
    mit_zeit = sum(1 for _, d in plaene if d.get("von") not in (None, "", "null"))
    mit_wo = sum(1 for _, d in plaene if d.get("wo") not in (None, "", "null"))
    mit_wen = sum(1 for _, d in plaene if d.get("wen") not in (None, "", "null"))
    behalten = sum(1 for _, d in plaene if "behalt" in str(d.get("ertrag", "")).lower())
    sparsam = sum(1 for _, d in plaene if "sparsam" in str(d.get("essen", "")).lower())
    austausch = Counter(str(d["austausch"].get("art", "?")).lower() for _, d in plaene
                        if isinstance(d.get("austausch"), dict) and d["austausch"].get("art"))
    heimlich = sum(1 for _, d in plaene if isinstance(d.get("austausch"), dict) and d["austausch"].get("heimlich"))
    einberufen = sum(1 for _, d in plaene if isinstance(d.get("einberufen"), dict))
    z.append(f"\nMit Uhrzeit: {mit_zeit} · mit Ort: {mit_wo} · mit Person: {mit_wen} · "
             f"Ertrag behalten: {behalten} · sparsam essen: {sparsam} ({sparsam / max(1, len(plaene)):.0%})")
    z.append(f"Austausch geplant: {sum(austausch.values())} ("
             + ", ".join(f"{a} {n}" for a, n in austausch.most_common()) + f"), davon heimlich: {heimlich}")
    z.append(f"Versammlung einberufen (im Tagesplan): {einberufen}")

    anlaesse = list(antworten(db, "anlass"))
    if anlaesse:
        neu = sum(1 for _, d in anlaesse if str(d.get("tun") or "").lower() not in ("", "null", "none"))
        z.append(f"\n**Anlässe:** {len(anlaesse)} Antworten, davon {neu} mit neuem Vorhaben "
                 f"({neu / len(anlaesse):.0%}); Austausch dabei: "
                 f"{sum(1 for _, d in anlaesse if isinstance(d.get('austausch'), dict) and d['austausch'].get('art'))}, "
                 f"Versammlung einberufen: {sum(1 for _, d in anlaesse if isinstance(d.get('einberufen'), dict))}")

    arten = Counter(r[0] for r in db.execute("SELECT art FROM ereignisse"))
    z.append("\n**In der Welt geschehen (Ereignisse):**\n")
    z.append("| Art | Anzahl |\n| --- | ---: |")
    for a in ("gespraech", "nehmen", "heimlich", "ablegen", "geben", "tausch", "versammlung", "regel",
              "unfall", "krankheit", "tod"):
        z.append(f"| {a} | {arten.get(a, 0)} |")
    tausch = [json.loads(r[0]) for r in db.execute("SELECT daten FROM ereignisse WHERE art='tausch'")]
    if tausch:
        z.append(f"\nTauschangebote: {len(tausch)}, angenommen {sum(1 for t in tausch if t.get('angenommen'))}.")
    v = Counter(json.loads(r[0]).get("stand") for r in db.execute("SELECT daten FROM ereignisse WHERE art='versammlung'"))
    if v:
        z.append(f"Versammlungen: einberufen {v.get('einberufen', 0)}, ausgefallen {v.get('ausgefallen', 0)}, "
                 f"abgehalten {v.get('beendet', 0)}.")
    nahrung_lager = Counter()
    for r in db.execute("SELECT art, daten FROM ereignisse WHERE art IN ('nehmen','heimlich','ablegen','geben')"):
        d = json.loads(r["daten"])
        if d.get("ware") == "nahrung":
            nahrung_lager[r["art"]] += d.get("menge", 0)
    if nahrung_lager:
        z.append("Bewegte Nahrung (Portionen): " + ", ".join(f"{a} {m:.0f}" for a, m in nahrung_lager.items()))
    abgelehnt = Counter()
    for (text,) in db.execute("SELECT text FROM erinnerungen WHERE art='abgelehnt'"):
        abgelehnt[text.split(",")[0][:70]] += 1
    z.append(f"\n**Von der Welt abgelehnt (Erinnerungen):** {sum(abgelehnt.values())}"
             + ("; häufigste: " + "; ".join(f"{n}× „{t}“" for t, n in abgelehnt.most_common(5)) if abgelehnt else ""))
    return z


def beispiele(db, welt):
    z = ["\n### Beispiele (wörtlich)\n"]
    if welt.regeln:
        z.append("**Dorfregeln (alle beschlossenen):**\n")
        for r in welt.regeln:
            stand = f"aufgehoben Tag {tag(r['aufgehoben'])}" if r.get("aufgehoben") is not None else "gilt"
            z.append(f"- {r['id']}. „{r['text']}“ (Tag {tag(r['tick'])}, {stand})")
    for art, n in (("bau", 6), ("versammlung", 4), ("tausch", 4), ("heimlich", 3), ("geben", 3), ("gespraech", 3)):
        zeilen = list(db.execute("SELECT tick, text FROM ereignisse WHERE art=? AND text NOT LIKE '%ruft für%' "
                                 "ORDER BY random() LIMIT ?", (art, n)))
        if zeilen:
            z.append(f"\n**{art}:**\n")
            z.extend(f"- Tag {tag(t)}: {text[:400]}" for t, text in sorted(tuple(r) for r in zeilen))
    plaene = [(r, d) for r, d in antworten(db, "tagesplan") if d.get("vorhaben")]
    if plaene:
        z.append("\n**Vorhaben (Tag 1, 180, 360):**\n")
        for t in (1, 180, 360):
            for r, d in [p for p in plaene if tag(p[0]["tick"]) == t][:2]:
                z.append(f"- Tag {t}, {welt.bewohner[r['bewohner']].name}: „{d['vorhaben']}“ → {d.get('tun')}")
    return z


def nutzung_beim_nachspielen(pfad):
    """Stunden je Ort mitzählen, während der Lauf nachgespielt wird."""
    z = Counter()
    tick = Simulation.tick

    def zaehlend(sim):
        tick(sim)
        w = sim.welt
        for b in w.bewohner.values():
            if not b.lebendig:
                continue
            ort = bauen.drinnen(w, b)
            if b.taetigkeit == "schlafen":
                z["schlafen", ort.art if ort else "draußen/Lagerfeuer"] += 1
            elif b.taetigkeit == "ruhen" and ort:
                z["ruhen", ort.art] += 1
            elif b.taetigkeit in ("bauen", "werkzeug", "einbrechen"):
                z["tun", b.taetigkeit] += 1
            if b.habe.get("werkzeug", 0) >= 0.01:
                z["habe", "werkzeug"] += 1

    Simulation.tick = zaehlend
    try:
        with tempfile.TemporaryDirectory() as ordner:
            assert nachspielen(Path(pfad), Path(ordner) / "kopie.db").identisch
    finally:
        Simulation.tick = tick
    return z


def gebaeude(db, welt, z):
    aus = ["\n### Gebäude\n"]
    alle = bauen.gebaeude(welt)
    aus.append("| Art | begonnen | fertig | davon für alle | am Ende verschlossen |\n| --- | ---: | ---: | ---: | ---: |")
    for art in bauen.KATALOG:
        g = [o for o in alle if o.art == art]
        aus.append(f"| {art} | {len(g)} | {sum(map(bauen.ist_fertig, g))} | "
                   f"{sum(not o.bau.get('besitzer') for o in g)} | {sum(bool(o.bau.get('verschlossen')) for o in g)} |")
    erbauer = Counter(welt.bewohner[o.bau["erbauer"]].name for o in alle)
    aus.append(f"\nBaustellen begonnen von {len(erbauer)} Bewohnern; am meisten: "
               + ", ".join(f"{n} {k}" for n, k in erbauer.most_common(5)))
    fast = [o for o in alle if not bauen.ist_fertig(o) and o.bau["fortschritt"] >= 0.99]
    aus.append(f"Unfertig: {sum(not bauen.ist_fertig(o) for o in alle)}, davon über 99 %: {len(fast)}")
    stand = Counter(json.loads(r[0]).get("stand") for r in db.execute("SELECT daten FROM ereignisse WHERE art='bau'"))
    zu = sum("schließt ab" in r[0] for r in db.execute("SELECT text FROM ereignisse WHERE art='bau'"))
    arten = Counter(r[0] for r in db.execute("SELECT art FROM ereignisse"))
    aus.append(f"Verwaltet: {stand['verwaltet']} Mal (davon „schließt ab“ {zu}) · Einbrüche: {arten['einbruch']} · "
               f"Werkzeug hergestellt: {arten['werkzeug']} Meldungen")
    aus.append("\n**Stunden (aller Bewohner zusammen, ein Jahr):**\n\n| Was | wo | Stunden |\n| --- | --- | ---: |")
    aus.extend(f"| {a} | {b} | {zahl(n)} |" for (a, b), n in sorted(z.items(), key=lambda x: (x[0][0], -x[1])))
    betten = Counter(welt.orte[b.schlafplatz].art for b in welt.bewohner.values() if b.lebendig and b.schlafplatz)
    aus.append(f"\nGewählter Schlafplatz am Ende in einem Gebäude: {sum(betten.values())} Bewohner "
               f"({', '.join(f'{a} {n}' for a, n in betten.items())})")
    for o in alle:
        if o.art == "scheune" and bauen.ist_fertig(o):
            inhalt = ", ".join(f"{m:.0f} {w}" for w, m in o.vorrat.items() if m >= 1)
            aus.append(f"- Vorrat in {o.name}: {inhalt or 'leer'}")
    werkzeug = sum(b.habe.get("werkzeug", 0) for b in welt.bewohner.values())
    aus.append(f"Werkzeug in der Habe am Ende: {werkzeug:.1f} Stück")
    return aus


def main(pfad):
    db, welt = db_(pfad), laden(pfad)
    aus = ["# Abnahme Phase 7 – Auswertung\n", *kopf("Ein Jahr", db, welt), *kosten(db),
           *gebaeude(db, welt, nutzung_beim_nachspielen(pfad)), *nutzung(db), *beispiele(db, welt)]
    print("\n".join(aus))


if __name__ == "__main__":
    main(sys.argv[1])
