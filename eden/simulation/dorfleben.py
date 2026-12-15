"""Tagespläne der regelgesteuerten Menschen in der Windows-Welt und gemeinsame Freizeit."""

import random

from eden.simulation import arbeit, bauen, familie, feuer, handwerk, kalender, kinder, wetter
from eden.simulation.gespraeche import beziehung
from eden.simulation.modell import Bewohner, Welt

WERKE = ("eine geschnitzte Eule", "einen Weidenkorb", "ein kleines Holzboot", "eine Tonflöte",
         "einen geflochtenen Gürtel", "einen Glücksstein", "einen bemalten Kreisel")
FREIZEIT = ("musizieren", "spielen", "tanzen")


def _bau(welt: Welt, b: Bewohner, lager: dict) -> dict | None:
    # Nur öffentliche Projekte. Erst vollenden, dann nach tatsächlichem Bedarf erweitern.
    offen = next((o for o in bauen.baustellen(welt) if not o.bau.get("besitzer")), None)
    if offen:
        return {"ort": offen.id, "material": "lager"}
    gebaeude = list(bauen.gebaeude(welt))
    plaetze = sum(bauen.SCHLAFPLAETZE.get(o.art, 0) for o in gebaeude if not o.bau.get("besitzer"))
    n = sum(b.lebendig for b in welt.bewohner.values())
    if plaetze and not any(o.art == "werkstatt" for o in gebaeude) and lager.get("stein", 0) >= 60:
        art, name = "werkstatt", "Dorfwerkstatt"
    elif plaetze < n:
        art = "haus" if lager.get("stein", 0) >= 80 else "hütte"
        namen = ("Birkenhof", "Weidenhaus", "Lindenstube", "Haus am Steg", "Kleehof", "Uferstube", "Apfelhof")
        name = next((n for n in namen if all(o.name != n for o in gebaeude)), f"Haus {len(gebaeude) + 1}")
    else:
        return None
    if lager.get("holz", 0) < bauen.KATALOG[art].holz + 100:
        return None
    wo = "Ostufer" if len(gebaeude) % 2 else "Brunnen"
    return bauen.aus_antwort(welt, b, {"art": art, "name": name, "wo": wo,
                                       "fuer": "alle", "material": "lager"})[0]


def _unterkunft(welt: Welt, b: Bewohner) -> None:
    if b.schlafplatz is not None:
        return
    for o in bauen.gebaeude(welt):
        if o.art not in bauen.SCHLAFPLAETZE or o.bau.get("besitzer") or not bauen.ist_fertig(o):
            continue
        belegt = sum(x.schlafplatz == o.id and x.lebendig for x in welt.bewohner.values())
        if belegt < bauen.SCHLAFPLAETZE[o.art] and not bauen.schlafplatz_waehlen(welt, b, o.name):
            welt.melde("einzug", f"{b.name} hat in {o.name} einen Schlafplatz gefunden.", (b.id,), ort=o.id)
            return


def _vorhaben(welt: Welt, p: dict) -> str:
    """Das sichtbare Vorhaben beschreibt den Plan, auch wenn später etwas dazwischenkommt."""
    def aufgabe(teil: dict) -> str:
        tun = teil["tun"]
        if tun == "bauen":
            return "Weiterbauen an der Baustelle " + welt.orte[teil["bau"]["ort"]].name
        if tun == "handwerk":
            return "Anfertigen: " + teil["werkstueck"]
        if tun in (*FREIZEIT, "gehen"):
            was = "Ausflug" if tun == "gehen" else tun.capitalize()
            return f"{was} ({welt.orte[teil['wo']].name})"
        return {"ernten": "Die Ernte einbringen", "säen": "Die Felder bestellen",
                "sammeln": "Essbares sammeln", "steine": "Steine brechen", "holzen": "Holz holen",
                "werkzeug": "Werkzeug herstellen", "umherstreifen": "Die Umgebung erkunden"}.get(tun, tun)
    text = aufgabe(p)
    if "danach" in p:
        text += f" · ab {p['bis']} Uhr: " + aufgabe(p["danach"])
    if "schenken" in p:
        text += " · Geschenk für " + welt.bewohner[p["treffen"]].name
    return text


def planen(welt: Welt, stunde: int) -> None:
    if not welt.aufzeichnungen.get("dorfleben") or stunde != 7:
        return
    tag = welt.tick // welt.ticks_pro_tag
    orte = {o.art: o for o in welt.orte.values()}
    lager = orte["lager"].vorrat
    erwachsene = [b for b in welt.bewohner.values() if b.lebendig and kinder.stufe(welt, b) == "erwachsen"
                  and (b.modell or welt.standardmodell) == "regeln"]
    erwachsene.sort(key=lambda b: b.id)
    if not erwachsene:
        return
    himmel = wetter.aktuell(welt)
    saison = kalender.zeitpunkt(welt.tick, welt.ticks_pro_tag).jahreszeit
    draussen = himmel["art"] not in ("Regen", "Schnee", "Dürre")
    treff = orte.get("ostufer") if draussen and tag % 3 == 1 else None
    treff = treff or orte["schlafplatz"]
    bedarf = arbeit.waehle_arbeit(welt)
    for i, b in enumerate(erwachsene):
        if b.plan.get("tag") == tag:
            continue
        _unterkunft(welt, b)
        if familie.partner(b):
            kinderzahl = sum(b.id in x.eltern for x in welt.bewohner.values())
            wunsch = random.Random(f"familie:{welt.startwert}:{b.id}").choice((0, 1, 2, 2, 3))
            kinder.wunsch_uebernehmen(welt, b, {"kind": kinderzahl < wunsch and lager.get("nahrung", 0) > 700})
        rng = random.Random(f"alltag:{welt.startwert}:{tag}:{b.id}")
        # Wechselnde Dienste. Auch bei kleinen Gruppen bleibt die Ernte abgesichert.
        rang = (i + tag) % len(erwachsene)
        anteil = rang / len(erwachsene)
        p = {"tag": tag, "von": 7 + rng.randrange(3), "bis": 15 + rng.randrange(3),
             "arbeit": "keine", "tun": "nichts", "essen": "normal", "ertrag": "lager"}
        # Auch nach erledigter Ernte verteilen sich die Leute auf mehrere Treffpunkte.
        ausflug = treff
        if not feuer.festtag(welt) and draussen:
            ausflug = rng.choice([orte.get("ostufer", treff), orte["brunnen"], treff, orte["schlafplatz"]])
        # Persönliche Vorlieben bleiben mehrere Wochen bestehen. Ein gemeinsamer
        # Treffpunkt bietet Gleichgesinnten Gelegenheit zum Zusammenspiel.
        interesse = random.Random(f"interesse:{welt.startwert}:{b.id}:{tag // 28}").choice(FREIZEIT)
        if draussen and not feuer.festtag(welt) and tag % 7 in (2, 5):
            ausflug = orte["brunnen"] if interesse == "spielen" else orte.get("ostufer", treff)
        aktion = None
        if bedarf and (anteil < 0.43 or (saison == "Herbst" and anteil < 0.63)):
            aktion = bedarf[0]
        elif anteil < 0.58 and lager.get("holz", 0) < arbeit.HOLZ_ZIEL:
            aktion = "holzen"
        elif anteil < 0.68 and lager.get("stein", 0) < arbeit.STEIN_ZIEL:
            aktion = "steine"
        elif 0.68 <= anteil < 0.84 and (bau := _bau(welt, b, lager)):
            p.update(tun="bauen", bau=bau)
        elif rang == len(erwachsene) - 1 and draussen and tag % 2 == 0:
            p.update(tun="umherstreifen")
        elif lager.get("werkzeug", 0) < 8 and anteil < 0.3 and "werkzeug" in arbeit.moegliche_arbeiten(welt, b):
            aktion = "werkzeug"
        elif rng.random() < 0.27 and len(handwerk.schaetze(welt, b)) < 4:
            p.update(tun="handwerk", werkstueck=rng.choice(WERKE), bis=p["von"] + 3)
        elif tag % 4 == 2 and draussen and b.persoenlichkeit.get("offenheit", 0.5) >= 0.5:
            p.update(tun="umherstreifen")
        else:
            p.update(tun=rng.choice(("gehen", interesse, interesse)), wo=ausflug.id)
        if aktion:
            p.update(tun=aktion, arbeit=aktion)
        # Eigene Stücke verschenken. Die Übergabe erfordert eine wirkliche Begegnung.
        eigene = [s for s in handwerk.schaetze(welt, b) if s["von"] == b.id]
        if eigene and len(erwachsene) > 1 and rng.random() < 0.45:
            andere = [x for x in erwachsene if x.id != b.id]
            partner = max(andere, key=lambda x: beziehung(b, x.id)["zuneigung"] + rng.random())
            p.update(treffen=partner.id, schenken={"wen": partner.id, "was": eigene[0]["was"], "stand": "offen"})
        if not feuer.festtag(welt) and not p.get("treffen") and rng.random() < 0.6:
            p["danach"] = {"tun": rng.choice((*FREIZEIT, interesse, interesse, "gehen")), "wo": ausflug.id,
                           "von": p["bis"], "bis": 20, "arbeit": "keine"}
        p["vorhaben"] = _vorhaben(welt, p)
        b.plan = {**bauen.gemerktes(b.plan), **p}


def _verwandt(welt: Welt, a: Bewohner, b: Bewohner) -> bool:
    def familie_von(x: Bewohner) -> set[int]:
        ids = {x.id, *x.eltern}
        for e in x.eltern:
            if e in welt.bewohner:
                ids.update(welt.bewohner[e].eltern)
        return ids
    return bool(familie_von(a) & familie_von(b))


def _kennenlernen(welt: Welt, leute: list[Bewohner], tag: int, ort: int) -> None:
    """Nur bei gemeinsamen Aktivitäten, ohne Wertungen für Sprachmodelle."""
    gruppe = [b for b in leute if (b.modell or welt.standardmodell) == "regeln"]
    rng = random.Random(f"treffen:{welt.startwert}:{tag}:{ort}")
    rng.shuffle(gruppe)
    for a, b in zip(gruppe[::2], gruppe[1::2], strict=False):
        for ich, du in ((a, b), (b, a)):
            r = dict(beziehung(ich, du.id))
            harmonie = random.Random(f"neigung:{welt.startwert}:{ich.id}:{du.id}").random()
            delta = 0.18 if harmonie > 0.28 else -0.07
            r["zuneigung"] = round(max(-1, min(1, r["zuneigung"] + delta)), 3)
            r["vertrauen"] = round(min(1, r["vertrauen"] + 0.08), 3)
            r["notiz"] = f"Gemeinsame Zeit am Treffpunkt {welt.orte[ort].name}."
            ich.beziehungen[str(du.id)] = r
        if familie.partner(a) or familie.partner(b) or min(kinder.alter(welt, x) for x in (a, b)) < 18:
            continue
        if _verwandt(welt, a, b):
            continue
        if min(beziehung(a, b.id)["zuneigung"], beziehung(b, a.id)["zuneigung"]) >= 0.45:
            familie._verbinden(a, b)
            welt.melde("partnerschaft", f"{a.name} und {b.name} gehen eine Partnerschaft ein.",
                       (a.id, b.id), stand="angenommen")


def _wettspiel(welt: Welt, leute: list[Bewohner], tag: int, ort: int) -> None:
    spieler = [b for b in leute if b.taetigkeit == "spielen"]
    if len(spieler) < 2 or tag - welt.aufzeichnungen.get("spieltag", -7) < 7:
        return
    welt.aufzeichnungen["spieltag"] = tag
    rng = random.Random(f"wettspiel:{welt.startwert}:{tag}:{ort}")
    spiel = rng.choice(("Ringwerfen", "Kegeln", "Würfelspiel", "Murmelspiel"))
    sieger, zweite = rng.sample(spieler, 2)
    titel = welt.aufzeichnungen.setdefault("spielsiege", {})
    vorher = welt.bewohner.get(titel.get(spiel))
    titel[spiel] = sieger.id
    text = f"{sieger.name} gewinnt beim {spiel} knapp vor {zweite.name}."
    if vorher is sieger:
        text += " Der Titel bleibt in denselben Händen."
    elif vorher is not None and vorher in spieler:
        text += f" Damit verliert {vorher.name} den Titel."
    welt.melde("wettspiel", text, tuple(b.id for b in spieler), ort=ort, spiel=spiel, sieger=sieger.id)


def begegnungen(welt: Welt, zufall: random.Random) -> None:
    """Nur wirklich Anwesende nennen. Ein Eintrag je Ort und Tag genügt."""
    gruppen: dict[int, list[Bewohner]] = {}
    for b in welt.bewohner.values():
        if b.lebendig and b.ziel in welt.orte and b.taetigkeit in (*FREIZEIT, "feiern"):
            gruppen.setdefault(b.ziel, []).append(b)
    for ort, leute in gruppen.items():
        if len(leute) < 2:
            continue
        tag = welt.tick // welt.ticks_pro_tag
        gesehen = welt.aufzeichnungen.setdefault("begegnungen", {})
        arten = {b.taetigkeit for b in leute}
        dorf = welt.aufzeichnungen.get("dorfleben")
        if dorf:
            _wettspiel(welt, leute, tag, ort)
        schluessel = f"fest:{ort}" if "feiern" in arten else str(ort)
        if gesehen.get(schluessel) == tag:
            continue
        gesehen[schluessel] = tag
        if dorf:
            _kennenlernen(welt, leute, tag, ort)
            if tag % 3 and "feiern" not in arten and not {"tanzen", "musizieren"} <= arten:
                continue
        if "feiern" in arten:
            was = "feiern " + (feuer.festtag(welt) or "zusammen")
        elif {"tanzen", "musizieren"} <= arten:
            was = "machen Musik und tanzen"
        elif len(arten) == 1:
            was = leute[0].taetigkeit + " zusammen"
        else:
            was = "verbringen Zeit miteinander"
        namen = ", ".join(b.name for b in leute[:-1]) + " und " + leute[-1].name
        if len(leute) > 4:
            namen = f"{leute[0].name}, {leute[1].name} und {len(leute) - 2} weitere"
        if len(arten) == 1 and "musizieren" in arten:
            was = "singen zusammen"
        art = "fest" if dorf and "feiern" in arten and welt.standardmodell == "regeln" else "begegnung"
        welt.melde(art, f"{namen} {was}. Ort: {welt.orte[ort].name}.",
                   tuple(b.id for b in leute), ort=ort)

