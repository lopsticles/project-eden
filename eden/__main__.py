"""Kommandozeile: `eden <befehl>` bzw. `python -m eden <befehl>`.

    eden neu        neue Welt erschaffen
    eden lauf       Welt weiterlaufen lassen
    eden status     Zustand der Welt
    eden bewohner   Bewohner auflisten oder einen genauer ansehen
    eden karte      Karte mit Orten und Bewohnern
    eden eingriff   als übergeordnete Instanz eingreifen (Dürre, Regen, Seuche, Vorrat, Aufräumen)
    eden server     Welt dauerhaft laufen lassen, Steuerung über Browser/API
    eden ki         Sprachmodelle: Status und Budget, Testanfrage
    eden nachspielen  aufgezeichneten Lauf ohne KI-Kosten wiederholen (in eine Kopie)
    eden sichern    Kopie der Welt anlegen (auch während der Server läuft)
    eden bericht    Dauerbetrieb: Laufzeit, Kosten je Monat, Fehler, Geschehen der letzten Tage
    eden protokoll  Ereignisprotokoll lesen
    eden info       Version und Einstellungen
"""

from __future__ import annotations

import argparse
import signal
import sys
from pathlib import Path

from eden import __version__
from eden.anzeige import ANZEIGE, todesursache, zustand
from eden.config import load_config
from eden.server import ansicht3d
from eden.simulation import austausch, eingriffe, kalender
from eden.simulation import karte as k
from eden.simulation.erschaffung import neue_welt
from eden.simulation.modell import BEDUERFNISSE, ZUEGE, Welt
from eden.simulation.schleife import Simulation
from eden.speicher import SpeicherFehler, ereignisse_lesen, laden, speichern
from eden.sperre import Schreibsperre, WeltGesperrt


def _zeit(welt: Welt, tick: int | None = None) -> str:
    return str(kalender.zeitpunkt(welt.tick if tick is None else tick, welt.ticks_pro_tag))


def _balken(wert: float, breite: int = 20) -> str:
    voll = round(wert / 100 * breite)
    return "█" * voll + "·" * (breite - voll)


def _pfad(args: argparse.Namespace, config: dict) -> Path:
    return Path(args.datei or config["speicher"]["datenbank"])


# --- Befehle -------------------------------------------------------------------------------


def befehl_info(args: argparse.Namespace, config: dict) -> int:
    welt = config["welt"]
    print(f"PROJECT EDEN {__version__}")
    print(f"Einstellungen: {welt['name']} · Startwert {welt['startwert']} · {welt['bewohner']} Bewohner")
    print(f"Datenbank: {_pfad(args, config)}")
    return 0


def befehl_neu(args: argparse.Namespace, config: dict) -> int:
    pfad = _pfad(args, config)
    if pfad.exists():
        if not args.ueberschreiben:
            print(f"Unter {pfad} gibt es schon eine Welt. Mit --ueberschreiben ersetzen.",
                  file=sys.stderr)
            return 1
        for datei in (pfad, Path(f"{pfad}-wal"), Path(f"{pfad}-shm")):  # WAL-Begleitdateien
            datei.unlink(missing_ok=True)
    welt_config = dict(config["welt"])
    for schluessel in ("name", "startwert", "bewohner"):
        if getattr(args, schluessel) is not None:
            welt_config[schluessel] = getattr(args, schluessel)
    welt = neue_welt(welt_config)
    speichern(welt, pfad)
    print(f"Die Welt {welt.name} ist erschaffen: {len(welt.bewohner)} Bewohner, "
          f"Startwert {welt.startwert}.")
    print(f"Gespeichert unter {pfad}. Weiter mit: eden lauf --tage 30")
    return 0


def befehl_lauf(args: argparse.Namespace, config: dict) -> int:
    pfad = _pfad(args, config)
    welt = laden(pfad)
    tpt = welt.ticks_pro_tag
    ticks = args.stunden * tpt // 24 + args.tage * tpt + args.jahre * kalender.ticks_pro_jahr(tpt)
    if ticks <= 0:
        print("Wie lange? Zum Beispiel: eden lauf --tage 30", file=sys.stderr)
        return 1

    start = welt.tick
    abbruch = {"angefordert": False}

    def bei_strg_c(signum, frame):
        if abbruch["angefordert"]:
            raise KeyboardInterrupt  # zweites Strg+C: sofort hart beenden
        abbruch["angefordert"] = True
        print("\nHalte nach dem aktuellen Tick an und speichere …", file=sys.stderr)

    from eden.ki_einrichtung import einrichten

    systeme, gateway, denken = einrichten(welt, config, pfad)
    alter_handler = signal.signal(signal.SIGINT, bei_strg_c)
    try:
        print(f"{welt.name}: {_zeit(welt)} → läuft {ticks} Stunden …", flush=True)
        if gateway is not None:
            st = gateway.status()
            print(f"  KI aktiv: {st['standard']} · Budget {st['ausgegeben']:.4f} $ von "
                  f"{st['budget']:.2f} $ verbraucht", flush=True)
        Simulation(welt, systeme).laufen(ticks, pfad, anhalten=lambda: abbruch["angefordert"])
        if denken is not None:  # ausstehende Pläne/Rückblicke noch nutzen, dann sichern
            denken.abschliessen(welt)
            speichern(welt, pfad)
    finally:
        signal.signal(signal.SIGINT, alter_handler)
        if gateway is not None:
            gateway.schliessen()
            st = gateway.status()
            print(f"  KI: bisher {st['ausgegeben']:.4f} $ von {st['budget']:.2f} $ verbraucht")

    neue = [e for e in ereignisse_lesen(pfad, ab_tick=start)]
    zeige = neue if args.alle else neue[-args.letzte:]
    if len(zeige) < len(neue):
        rest = len(neue) - len(zeige)
        wort = "früheres Ereignis" if rest == 1 else "frühere Ereignisse"
        print(f"  … {rest} {wort} (alle mit --alle)")
    for e in zeige:
        print(f"  {_zeit(welt, e.tick)} | {e.text}")
    status = "angehalten" if abbruch["angefordert"] else "jetzt"
    print(f"{welt.name} {status}: {_zeit(welt)} · {welt.tick - start} Stunden simuliert · gespeichert")
    return 130 if abbruch["angefordert"] else 0


def befehl_status(args: argparse.Namespace, config: dict) -> int:
    pfad = _pfad(args, config)
    welt = laden(pfad)
    lebend = [b for b in welt.bewohner.values() if b.lebendig]
    alter = [kalender.alter(welt, b.geburtstick) for b in lebend]
    print(f"Welt:      {welt.name} (Startwert {welt.startwert})")
    print(f"Zeit:      {_zeit(welt)}")
    tote = [b for b in welt.bewohner.values() if not b.lebendig]
    zeile = f"Bewohner:  {len(lebend)} lebend, {len(tote)} verstorben"
    if tote:
        ursachen: dict[str, int] = {}
        for b in tote:
            text = todesursache(b)
            ursachen[text] = ursachen.get(text, 0) + 1
        zeile += " (" + ", ".join(f"{n}× {u}" for u, n in ursachen.items()) + ")"
    print(zeile)
    if "duerre" in welt.lage:
        d = welt.lage["duerre"]
        rest = (d["bis"] - welt.tick) / welt.ticks_pro_tag
        print(f"Lage:      Dürre ({d['staerke']:.0%}), noch {rest:.0f} Tage")
    kranke = sum(b.krankheit > 0 for b in lebend)
    if kranke:
        print(f"Krank:     {kranke}")
    if alter:
        print(f"Alter:     {min(alter)}–{max(alter)} Jahre, Schnitt {sum(alter) / len(alter):.1f}")
        taetig = {}
        for b in lebend:
            taetig[b.taetigkeit] = taetig.get(b.taetigkeit, 0) + 1
        print("Tätigkeit: " + ", ".join(f"{n} {t}" for t, n in sorted(taetig.items())))
        print("Zustand (Schnitt / schlechtester):")
        for bedarf in BEDUERFNISSE:
            werte = [b.beduerfnisse[bedarf] for b in lebend]
            print(f"  {ANZEIGE[bedarf]:<11} {sum(werte) / len(werte):5.0f} / {min(werte):3.0f}  "
                  f"{_balken(sum(werte) / len(werte))}")
    for o in welt.orte.values():
        if o.art == "lager":
            v = o.vorrat
            print(f"Lager:     Nahrung {v.get('nahrung', 0):.0f} · Holz {v.get('holz', 0):.0f} · "
                  f"Stein {v.get('stein', 0):.0f}")
        elif o.art == "feld":
            v = o.vorrat
            print(f"{o.name + ':':<10} bestellt {v.get('aussaat', 0):3.0f} % · "
                  f"auf dem Feld {v.get('ertrag', 0):.0f} Portionen")
    print(f"Datenbank: {pfad}")
    return 0


def befehl_bewohner(args: argparse.Namespace, config: dict) -> int:
    welt = laden(_pfad(args, config))
    if args.id is None:
        print(f"{'ID':>3}  {'Name':<11} {'':1}  {'Alter':>5}  {'Sätt':>4} {'Durst':>5} "
              f"{'Energ':>5} {'Gesund':>6}  {'Tätigkeit':<10} Zustand")
        for b in welt.bewohner.values():
            alter = kalender.alter(welt, b.geburtstick)
            w = b.beduerfnisse
            print(f"{b.id:>3}  {b.name:<11} {b.geschlecht:1}  {alter:>5}  {w['saettigung']:4.0f} "
                  f"{w['durst']:5.0f} {w['energie']:5.0f} {w['gesundheit']:6.0f}  {b.taetigkeit:<10} "
                  f"{zustand(b)}")
        return 0

    b = welt.bewohner.get(args.id)
    if b is None:
        print(f"Keinen Bewohner mit ID {args.id}", file=sys.stderr)
        return 1
    print(f"{b.name} ({'weiblich' if b.geschlecht == 'w' else 'männlich'}, "
          f"{kalender.alter(welt, b.geburtstick)} Jahre, "
          f"{'lebt' if b.lebendig else 'verstorben'})")
    if not b.lebendig:
        print(f"  Gestorben:       {_zeit(welt, b.todestick)} – "
              f"{todesursache(b)}")
    print(f"  Ort:             {b.x:.1f}, {b.y:.1f}")
    print(f"  Konstitution:    {b.konstitution:.2f}" + (f" · Krankheit {b.krankheit:.0f}"
                                                        if b.krankheit else ""))
    print(f"  Geboren:         {_zeit(welt, b.geburtstick) if b.geburtstick >= 0 else 'vor Beginn der Welt'}")
    print(f"  Sprachmodell:    {b.modell or '– (Regeln)'}")
    ziel = f" → {welt.orte[b.ziel].name}" if b.ziel in welt.orte else ""
    print(f"  Tätigkeit:       {b.taetigkeit}{ziel}")
    print(f"  Zustand:         {zustand(b)}")
    print(f"  Habe:            {austausch.habe_text(b)}")
    for bedarf in BEDUERFNISSE:
        wert = b.beduerfnisse[bedarf]
        print(f"    {ANZEIGE[bedarf]:<11}  {wert:3.0f}  {_balken(wert)}")
    print("  Persönlichkeit:  " + ", ".join(f"{ANZEIGE[k]} {b.persoenlichkeit[k]:.2f}" for k in ZUEGE))
    if args.erinnerungen:
        from eden.simulation import gedaechtnis

        auswahl = gedaechtnis.auswaehlen(welt, b, anzahl=args.erinnerungen)
        print(f"  Erinnerungen ({len(b.gedaechtnis)} im Gedächtnis, die {len(auswahl)} prägendsten):")
        for e in auswahl:
            print(f"    [{e.wichtigkeit:2}] {_zeit(welt, e.tick)} | {e.text}")
    return 0


def befehl_protokoll(args: argparse.Namespace, config: dict) -> int:
    pfad = _pfad(args, config)
    welt = laden(pfad)
    ereignisse = list(ereignisse_lesen(pfad))
    if args.art:
        ereignisse = [e for e in ereignisse if e.art == args.art]
    if args.bewohner is not None:
        ereignisse = [e for e in ereignisse if args.bewohner in e.beteiligte]
    for e in ereignisse[-args.letzte:] if args.letzte else ereignisse:
        print(f"{_zeit(welt, e.tick)} | {e.text}")
    if not ereignisse:
        print("Keine passenden Ereignisse.")
    return 0


def befehl_eingriff(args: argparse.Namespace, config: dict) -> int:
    pfad = _pfad(args, config)
    welt = laden(pfad)
    try:
        if args.art == "duerre":
            text = eingriffe.duerre(welt, args.tage, args.staerke)
        elif args.art == "regen":
            text = eingriffe.regen(welt)
        elif args.art == "seuche":
            text = eingriffe.seuche(welt, args.anteil)
        elif args.art == "baustellen":
            text = eingriffe.baustellen_entfernen(welt)
        elif args.art == "regeln":
            text = eingriffe.doppelte_regeln(welt)
        elif args.art == "alle_regeln":
            text = eingriffe.alle_regeln(welt)
        elif args.art == "baustellennamen":
            text = eingriffe.baustellen_umbenennen(welt)
        else:
            text = eingriffe.vorrat(welt, nahrung=args.nahrung, holz=args.holz, stein=args.stein)
    except eingriffe.EingriffFehler as fehler:
        print(f"Eingriff nicht möglich: {fehler}", file=sys.stderr)
        return 1
    speichern(welt, pfad)
    print(f"{_zeit(welt)} | {text}")
    return 0


ORT_ZEICHEN = {
    "brunnen": "B", "lager": "L", "schlafplatz": "*", "feld": "F", "holzplatz": "H",
    "steinbruch": "S", "ostufer": "O",
}
FARBEN = {  # ANSI-Farben fürs Terminal
    k.WIESE: "32", k.WALD: "32;2", k.FLUSS: "34;1", k.BRUECKE: "33", k.WEG: "33",
    k.FELD: "33;1", k.FELS: "37;2", k.PLATZ: "37", "ort": "35;1", "bewohner": "31;1",
}


def befehl_karte(args: argparse.Namespace, config: dict) -> int:
    welt = laden(_pfad(args, config))
    farbe = args.farbe == "immer" or (args.farbe == "auto" and sys.stdout.isatty())
    felder = [list(zeile) for zeile in welt.karte]
    art = [["gelaende"] * len(zeile) for zeile in welt.karte]
    for o in welt.orte.values():
        felder[o.y][o.x], art[o.y][o.x] = ORT_ZEICHEN.get(o.art, "?"), "ort"
    if not args.ohne_bewohner:
        for b in welt.bewohner.values():
            if b.lebendig:
                x, y = int(b.x), int(b.y)
                felder[y][x], art[y][x] = "@", "bewohner"

    print(f"{welt.name} · {_zeit(welt)}")
    for zeile, arten in zip(felder, art, strict=True):
        if farbe:
            teile = []
            for zeichen, a in zip(zeile, arten, strict=True):
                code = FARBEN[a] if a != "gelaende" else FARBEN.get(zeichen, "0")
                teile.append(f"\033[{code}m{zeichen}\033[0m")
            print("".join(teile))
        else:
            print("".join(zeile))
    gelaende = "  ".join(f"{z} {n}" for z, n in k.GELAENDE_NAMEN.items())
    orte = "  ".join(f"{ORT_ZEICHEN.get(o.art, '?')} {o.name}" for o in welt.orte.values() if o.art != "feld")
    print(f"Gelände: {gelaende}")
    print(f"Orte:    {orte}  F Feld" + ("" if args.ohne_bewohner else "  @ Bewohner"))
    return 0


def befehl_server(args: argparse.Namespace, config: dict) -> int:
    try:
        import uvicorn

        from eden.server.app import erstelle_app
        from eden.server.laufzeit import Laufzeit
    except ImportError:
        print("Für den Server fehlen Pakete. Bitte installieren: pip install -e \".[server]\"",
              file=sys.stderr)
        return 1
    import secrets

    pfad = _pfad(args, config)
    nur_lokal = args.host in ("127.0.0.1", "localhost", "::1")
    schluessel = args.schluessel or config.get("server", {}).get("schluessel") or None
    if schluessel is None and not nur_lokal:
        schluessel = secrets.token_urlsafe(9)  # im Netz nie ohne Schlüssel
        erzeugt = True
    else:
        erzeugt = False
    from eden.server.laufzeit import tempo_aus_tagen

    tempo = tempo_aus_tagen(args.tage_je_stunde) if args.tage_je_stunde is not None else args.tempo
    laufzeit = Laufzeit(pfad, tempo=tempo, pausiert=args.pausiert, config=config)
    adresse = f"http://{'localhost' if args.host in ('127.0.0.1', 'localhost') else args.host}:{args.port}"
    # flush: Im Dienstbetrieb (systemd-Journal) sonst erst viel später oder gar nicht sichtbar
    tage = laufzeit.tempo * 3600 / 24
    print(f"{laufzeit.welt.name}: {_zeit(laufzeit.welt)} · Tempo "
          f"{'maximal' if laufzeit.tempo == 0 else f'{tage:g} Simulationstage je Stunde'}"
          f"{' · pausiert' if laufzeit.pausiert else ''}", flush=True)
    print(f"Server läuft auf {adresse} (API-Doku: {adresse}/docs). Beenden mit Strg+C.", flush=True)
    if schluessel:
        if erzeugt:
            # Nur der frisch erzeugte Schlüssel wird gezeigt – sonst käme niemand an ihn heran.
            print(f"Zugangsschlüssel zum Steuern: {schluessel}  (neu erzeugt – fest einstellen mit "
                  "[server] schluessel in config.local.toml)", flush=True)
        else:
            # Ein fester Schlüssel gehört nicht ins Log (im Dienstbetrieb landet alles im Journal).
            herkunft = "--schluessel" if args.schluessel else "config.local.toml"
            print(f"Zugangsschlüssel zum Steuern: gesetzt (aus {herkunft}, wird nicht angezeigt)", flush=True)
        if not args.schluessel_pflicht:
            print("Vom Server-Rechner selbst geht es ohne Schlüssel (--schluessel-pflicht ändert das).",
                  flush=True)

    def gemeldet() -> None:
        print(f"{laufzeit.welt.name} angehalten bei {_zeit(laufzeit.welt)} · gespeichert", flush=True)

    app = erstelle_app(laufzeit, schluessel=schluessel, lokal_vertrauen=not args.schluessel_pflicht,
                       nach_beenden=gemeldet)
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
    return 0


def befehl_start(args: argparse.Namespace, config: dict) -> int:
    """Launcher (Phase 10.3): Startseite im Browser, nur für diesen Rechner."""
    try:
        import uvicorn

        from eden.server.launcher import erstelle_launcher
    except ImportError:
        print("Für den Start fehlen Pakete. Bitte installieren: pip install -e \".[server]\"",
              file=sys.stderr)
        return 1
    import socket
    import threading
    import webbrowser

    adresse = f"http://localhost:{args.port}/"
    with socket.socket() as probe:  # schon belegt? Dann läuft Eden vermutlich schon – dorthin
        belegt = probe.connect_ex(("127.0.0.1", args.port)) == 0
    if belegt:
        print(f"Auf {adresse} läuft schon etwas (vermutlich Eden) – öffne die Seite.", flush=True)
        if not args.ohne_browser:
            webbrowser.open(adresse)
        return 0

    def gemeldet() -> None:
        print("Welt angehalten · gespeichert", flush=True)

    umschalter = erstelle_launcher(".", nach_beenden=gemeldet, port=args.port)
    print(f"PROJECT EDEN läuft auf {adresse} – dieses Fenster offen lassen. Beenden mit Strg+C "
          "oder Fenster schließen.", flush=True)
    if not args.ohne_browser:
        threading.Timer(1.0, webbrowser.open, args=(adresse,)).start()
    uvicorn.run(umschalter, host="127.0.0.1", port=args.port, log_level="warning")
    return 0


def befehl_ki(args: argparse.Namespace, config: dict) -> int:
    from eden.gateway.anbieter import Anfrage
    from eden.gateway.gateway import Gateway

    pfad = _pfad(args, config)
    protokoll = pfad if pfad.is_file() else None
    if protokoll is not None:
        laden(pfad)  # stellt sicher, dass die Datenbank aktuell ist (Tabelle ki_anfragen)
    gateway = Gateway(config, protokoll=protokoll)
    try:
        if args.aktion == "status":
            st = gateway.status()
            print(f"Standardmodell: {st['standard']}")
            print(f"Budget:         {st['ausgegeben']:.4f} $ von {st['budget']:.2f} $ ausgegeben "
                  f"(noch {st['verbleibend']:.4f} $)" + ("" if protokoll else " – keine Welt"))
            if st["budget_monat"] is not None:
                print(f"Monatslimit:    {st['ausgegeben_monat']:.4f} $ von {st['budget_monat']:.2f} $ im {st['monat']}")
            print("Anbieter:")
            for name, art in st["anbieter"].items():
                einstellung = config.get("anbieter", {}).get(name, {})
                schluessel = "Schlüssel eingetragen" if einstellung.get("schluessel") else \
                    ("kein Schlüssel" if art == "openrouter" else "")
                print(f"  {name:<12} {art:<11} {schluessel}")
            if protokoll is not None:
                import sqlite3
                from contextlib import closing
                with closing(sqlite3.connect(pfad)) as db:
                    anzahl, fehler, ein, aus = db.execute(
                        "SELECT COUNT(*), COALESCE(SUM(1 - erfolg), 0), COALESCE(SUM(tokens_ein), 0), "
                        "COALESCE(SUM(tokens_aus), 0) FROM ki_anfragen").fetchone()
                def zahl(n: int) -> str:
                    return f"{n:,}".replace(",", ".")
                print(f"Anfragen:       {zahl(anzahl)} ({zahl(fehler)} fehlgeschlagen), "
                      f"{zahl(ein)} Tokens hinein, {zahl(aus)} heraus")
            return 0

        modell = args.modell or (gateway.standard if gateway.standard != "regeln" else "test")
        anbieter_name, modellname = gateway.aufloesen(modell)
        if gateway.arten.get(anbieter_name) == "openrouter" and \
                not config.get("anbieter", {}).get(anbieter_name, {}).get("schluessel"):
            print(f"Für '{anbieter_name}' ist kein Schlüssel eingetragen. In config.local.toml:\n"
                  f"  [anbieter.{anbieter_name}]\n  schluessel = \"sk-or-…\"", file=sys.stderr)
            return 1
        anfrage = Anfrage(zweck="test", max_tokens=150, nachrichten=[
            {"role": "system", "content": "Du bist ein Bewohner eines mittelalterlichen Dorfes. "
             "Antworte immer als JSON-Objekt mit dem Feld \"antwort\" (ein oder zwei Sätze, Deutsch)."},
            {"role": "user", "content": args.frage},
        ])
        preis = gateway.preis(anbieter_name, modellname)
        if preis is None:
            print(f"Preis für {modell} unbekannt – nicht gefragt.", file=sys.stderr)
            return 1
        print(f"Frage an {modell} (höchstens etwa {gateway.hoechstkosten(anfrage, preis):.5f} $) …",
              flush=True)
        antwort = gateway.fragen(anfrage, modell)
        if not antwort.erfolg:
            print(f"Fehler: {antwort.fehler}", file=sys.stderr)
            if antwort.text:
                print(f"Rohantwort: {antwort.text[:300]}", file=sys.stderr)
            return 1
        print(f"Antwort: {antwort.daten.get('antwort', antwort.text) if antwort.daten else antwort.text}")
        print(f"         {antwort.tokens_ein} Tokens hinein, {antwort.tokens_aus} heraus · "
              f"{antwort.kosten:.6f} $ · {antwort.dauer:.1f} s")
        return 0
    finally:
        gateway.schliessen()


def befehl_ansicht(args: argparse.Namespace, config: dict) -> int:
    """`eden ansicht holen`: gebauten Godot-Web-Export laden; danach Server neu starten."""
    try:
        stand = ansicht3d.holen(ansicht3d.ZIEL)
    except ansicht3d.HolenFehler as fehler:
        print(f"Fehler: {fehler}", file=sys.stderr)
        return 1
    print(f"3D-Ansicht geholt ({stand}) → {ansicht3d.ZIEL}")
    print("Läuft der Server schon, ihn neu starten (Dienst: systemctl restart eden). "
          "Dann unter http://<Server>:8000/3d/")
    return 0


def befehl_bericht(args: argparse.Namespace, config: dict) -> int:
    from eden import bericht

    print(bericht.als_text(bericht.erstellen(_pfad(args, config), tage=args.tage)))
    return 0


def befehl_sichern(args: argparse.Namespace, config: dict) -> int:
    from eden.speicher import sichern

    pfad = _pfad(args, config)
    ordner = Path(args.ordner) if args.ordner else pfad.parent / "sicherung"
    ziel = sichern(pfad, ordner, behalten=args.behalten)
    print(f"Gesichert: {ziel} ({ziel.stat().st_size / 1e6:.1f} MB)")
    return 0


def befehl_nachspielen(args: argparse.Namespace, config: dict) -> int:
    from eden.nachspiel import nachspielen

    quelle, ziel = _pfad(args, config), Path(args.ziel)
    if not quelle.is_file():
        raise SpeicherFehler(f"Keine Welt unter {quelle}.")
    if ziel.resolve() == quelle.resolve():
        print("Die Kopie braucht eine eigene Datei (--ziel).", file=sys.stderr)
        return 1
    if ziel.exists():
        if not args.ueberschreiben:
            print(f"Unter {ziel} gibt es schon eine Welt. Mit --ueberschreiben ersetzen.", file=sys.stderr)
            return 1
        for datei in (ziel, Path(f"{ziel}-wal"), Path(f"{ziel}-shm")):
            datei.unlink(missing_ok=True)
    welt = laden(quelle)
    bis = None if args.bis_tag is None else args.bis_tag * welt.ticks_pro_tag
    print(f"Spiele {welt.name} nach ({quelle} → {ziel}) bis "
          f"{_zeit(welt, welt.tick if bis is None else min(bis, welt.tick))} …", flush=True)

    def fortschritt(w) -> None:
        if (w.tick // w.ticks_pro_tag) % 30 == 0:
            print(f"  {_zeit(w)}", flush=True)

    with Schreibsperre(ziel, wer="'eden nachspielen'"):
        try:
            bericht = nachspielen(quelle, ziel, bis, fortschritt)
        except ValueError as fehler:
            print(f"Fehler: {fehler}", file=sys.stderr)
            return 1
    print(f"Fertig: {bericht.ticks} Stunden, {bericht.antworten} KI-Antworten aus der Aufzeichnung "
          "(Kosten 0 $).")
    if bericht.abweichungen or bericht.fehlend:
        print(f"  Achtung: {bericht.abweichungen} Anfragen wichen vom Original ab, "
              f"{bericht.fehlend} waren nicht aufgezeichnet.")
    if bericht.verglichen:
        if bericht.identisch:
            print("  Vergleich mit dem Original: identisch.")
        else:
            print(f"  Vergleich mit dem Original: {len(bericht.unterschiede)} Unterschiede, z. B.:")
            for u in bericht.unterschiede[:10]:
                print(f"   - {u}")
    print(f"Die Kopie ist eine eigene Welt und kann weiterlaufen: eden lauf --datei {ziel} --tage 10")
    return 0 if not bericht.verglichen or bericht.identisch else 2


# --- Aufbau --------------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    gemeinsam = argparse.ArgumentParser(add_help=False)
    gemeinsam.add_argument("--datei", help="Datenbank der Welt (Standard aus config.toml)")

    parser = argparse.ArgumentParser(prog="eden", description="PROJECT EDEN – KI-Lebenssimulation")
    parser.add_argument("--version", action="version", version=f"PROJECT EDEN {__version__}")
    sub = parser.add_subparsers(dest="befehl", metavar="befehl")

    p = sub.add_parser("start", help="Startseite im Browser: Welt einrichten und starten (am einfachsten)")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--ohne-browser", action="store_true", help="Browser nicht selbst öffnen")
    p.set_defaults(funktion=befehl_start)

    p = sub.add_parser("info", parents=[gemeinsam], help="Version und Einstellungen")
    p.set_defaults(funktion=befehl_info)

    p = sub.add_parser("neu", parents=[gemeinsam], help="neue Welt erschaffen")
    p.add_argument("--name")
    p.add_argument("--startwert", type=int)
    p.add_argument("--bewohner", type=int)
    p.add_argument("--ueberschreiben", action="store_true", help="vorhandene Welt ersetzen")
    p.set_defaults(funktion=befehl_neu)

    p = sub.add_parser("lauf", parents=[gemeinsam], help="Welt weiterlaufen lassen")
    p.add_argument("--stunden", type=int, default=0)
    p.add_argument("--tage", type=int, default=0)
    p.add_argument("--jahre", type=int, default=0)
    p.add_argument("--letzte", type=int, default=15, help="so viele neue Ereignisse zeigen")
    p.add_argument("--alle", action="store_true", help="alle neuen Ereignisse zeigen")
    p.set_defaults(funktion=befehl_lauf)

    p = sub.add_parser("status", parents=[gemeinsam], help="Zustand der Welt")
    p.set_defaults(funktion=befehl_status)

    p = sub.add_parser("bewohner", parents=[gemeinsam], help="Bewohner auflisten oder ansehen")
    p.add_argument("id", type=int, nargs="?", help="ID eines Bewohners für Einzelheiten")
    p.add_argument("--erinnerungen", type=int, default=0, metavar="N",
                   help="die N prägendsten Erinnerungen zeigen")
    p.set_defaults(funktion=befehl_bewohner)

    p = sub.add_parser("karte", parents=[gemeinsam], help="Karte mit Orten und Bewohnern")
    p.add_argument("--ohne-bewohner", action="store_true")
    p.add_argument("--farbe", choices=("auto", "immer", "nie"), default="auto")
    p.set_defaults(funktion=befehl_karte)

    p = sub.add_parser("eingriff", help="als übergeordnete Instanz eingreifen")
    arten = p.add_subparsers(dest="art", metavar="art", required=True)
    q = arten.add_parser("duerre", parents=[gemeinsam], help="Dürre: Felder wachsen kaum, mehr Durst")
    q.add_argument("--tage", type=int, default=60)
    q.add_argument("--staerke", type=float, default=0.7, help="0 bis 1 (Standard 0.7)")
    arten.add_parser("regen", parents=[gemeinsam], help="beendet eine Dürre")
    q = arten.add_parser("seuche", parents=[gemeinsam], help="ein Teil der Bewohner erkrankt schwer")
    q.add_argument("--anteil", type=float, default=0.5, help="0 bis 1 (Standard 0.5)")
    arten.add_parser("baustellen", parents=[gemeinsam],
                     help="leere Baustellen entfernen (unter 1 %%; Material allen gehörender ins Lager)")
    arten.add_parser("regeln", parents=[gemeinsam], help="fast gleich lautende Dorfregeln streichen (die jüngere)")
    arten.add_parser("alle_regeln", parents=[gemeinsam], help="alle geltenden Dorfregeln aufheben")
    arten.add_parser("baustellennamen", parents=[gemeinsam], help="Bauten, die wie ein Bewohner heißen, umbenennen")
    q = arten.add_parser("vorrat", parents=[gemeinsam], help="Lager auffüllen oder plündern (minus)")
    for ware in ("nahrung", "holz", "stein"):
        q.add_argument(f"--{ware}", type=float, default=0.0)
    p.set_defaults(funktion=befehl_eingriff)

    p = sub.add_parser("server", parents=[gemeinsam], help="Welt dauerhaft laufen lassen (Web/API)")
    p.add_argument("--host", default="127.0.0.1", help="0.0.0.0 = im ganzen Netz erreichbar")
    p.add_argument("--port", type=int, default=8000)
    tempo = p.add_mutually_exclusive_group()
    tempo.add_argument("--tempo", type=float, help="simulierte Stunden pro echter Sekunde, 0 = maximal")
    tempo.add_argument("--tage-je-stunde", type=float,
                       help="Simulationstage je echter Stunde (ohne Angabe: zuletzt gewählt, sonst "
                            "[server] tage_je_stunde, sonst 1)")
    p.add_argument("--pausiert", action="store_true", default=None,
                   help="pausiert starten (ohne Angabe: wie beim letzten Beenden)")
    p.add_argument("--schluessel", help="Zugangsschlüssel zum Steuern (sonst aus config.local.toml)")
    p.add_argument("--schluessel-pflicht", action="store_true",
                   help="Schlüssel auch vom Server-Rechner selbst verlangen (z. B. hinter Proxy)")
    p.set_defaults(funktion=befehl_server)

    p = sub.add_parser("ki", parents=[gemeinsam], help="Sprachmodelle: Status, Testanfrage")
    aktionen = p.add_subparsers(dest="aktion", metavar="aktion", required=True)
    aktionen.add_parser("status", parents=[gemeinsam], help="Anbieter, Budget, bisherige Anfragen")
    q = aktionen.add_parser("test", parents=[gemeinsam], help="eine Testfrage stellen (kostet ggf. Cent-Bruchteile)")
    q.add_argument("frage", nargs="?", default="Wie war dein Tag?")
    q.add_argument("--modell", help="z. B. openrouter:qwen/qwen3.7-flash (Standard aus [ki] standard)")
    p.set_defaults(funktion=befehl_ki)

    p = sub.add_parser("ansicht", help="3D-Ansicht für den Browser holen (fertig gebaut, ohne Godot)")
    aktionen_ansicht = p.add_subparsers(dest="aktion", required=True)
    aktionen_ansicht.add_parser("holen", help=f"gebauten Godot-Web-Export aus dem Zweig '{ansicht3d.ZWEIG}' laden")
    p.set_defaults(funktion=befehl_ansicht)

    p = sub.add_parser("bericht", parents=[gemeinsam],
                       help="Dauerbetrieb: Laufzeit, Kosten je Monat, Fehler, Geschehen der letzten Tage")
    p.add_argument("--tage", type=float, default=7.0, help="Zeitraum in echten Tagen (Standard 7)")
    p.set_defaults(funktion=befehl_bericht)

    p = sub.add_parser("sichern", parents=[gemeinsam],
                       help="Kopie der Welt anlegen – auch während der Server läuft")
    p.add_argument("--ordner", help="wohin (Standard: Ordner „sicherung“ neben der Welt)")
    p.add_argument("--behalten", type=int, default=14, help="so viele Sicherungen behalten (Standard 14)")
    p.set_defaults(funktion=befehl_sichern)

    p = sub.add_parser("nachspielen", parents=[gemeinsam],
                       help="aufgezeichneten Lauf ohne KI-Kosten in einer Kopie wiederholen")
    p.add_argument("--ziel", required=True, help="Datei der Kopie (Quelle: --datei)")
    p.add_argument("--bis-tag", type=int, help="nur bis zu diesem Simulationstag (Standard: bis zum Ende)")
    p.add_argument("--ueberschreiben", action="store_true", help="vorhandene Kopie ersetzen")
    p.set_defaults(funktion=befehl_nachspielen)

    p = sub.add_parser("protokoll", parents=[gemeinsam], help="Ereignisprotokoll lesen")
    p.add_argument("--letzte", type=int, default=30, help="nur die letzten N (0 = alle)")
    p.add_argument("--art", help="nur eine Ereignisart, z. B. geburtstag")
    p.add_argument("--bewohner", type=int, help="nur Ereignisse mit diesem Bewohner")
    p.set_defaults(funktion=befehl_protokoll)
    return parser


SCHREIBENDE_BEFEHLE = (befehl_neu, befehl_lauf, befehl_eingriff)  # Server sperrt selbst


def _konsole_vertraeglich() -> None:
    """Zeichen wie „→“, die die Konsole nicht kann (Windows: cp1252), ersetzen statt abzustürzen."""
    for strom in (sys.stdout, sys.stderr):
        if hasattr(strom, "reconfigure"):
            try:
                strom.reconfigure(errors="replace")
            except (ValueError, OSError):  # schon geschlossen oder nicht umstellbar: so lassen
                pass


def main(argv: list[str] | None = None) -> int:
    _konsole_vertraeglich()
    args = build_parser().parse_args(argv)
    funktion = getattr(args, "funktion", befehl_info)
    if not hasattr(args, "datei"):
        args.datei = None
    config = load_config()
    try:
        if funktion in SCHREIBENDE_BEFEHLE:
            with Schreibsperre(_pfad(args, config), wer=f"'eden {args.befehl}'"):
                return funktion(args, config)
        return funktion(args, config)
    except WeltGesperrt as fehler:
        print(f"Fehler: {fehler}", file=sys.stderr)
        return 1
    except SpeicherFehler as fehler:
        print(f"Fehler: {fehler}", file=sys.stderr)
        if "Keine Welt" in str(fehler):
            print("Zuerst eine Welt erschaffen: eden neu", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
