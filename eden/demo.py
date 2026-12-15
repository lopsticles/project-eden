"""Lokale 2D- und 3D-Vorschau mit Beispieldaten, ohne Konfigurationsdateien oder Modellanbieter."""

import argparse
import socket
import subprocess
import tempfile
import threading
import webbrowser
from pathlib import Path

from eden.config import DEFAULTS
from eden.simulation.erschaffung import neue_welt
from eden.simulation.schleife import Simulation
from eden.speicher import speichern


def beispielwelt(pfad: Path) -> None:
    welt = neue_welt(dict(DEFAULTS["welt"], name="Eden · Demo", startwert=54644, bewohner=12))
    simulation = Simulation(welt)
    simulation.laufen(84)
    a, b = welt.bewohner[1], welt.bewohner[7]
    welt.melde("entdeckung", f"{welt.bewohner[11].name} entdeckt eine Spur im Wald.", (11,))
    simulation.laufen(9)
    welt.melde("geschichte", f"{welt.bewohner[3].name} erzählt am Feuer die Geschichte "
               "von den sieben Schatten.", (3, a.id, b.id))
    simulation.laufen(3)
    ostufer = next(o for o in welt.orte.values() if o.art == "ostufer")
    for gast in (a, b):
        gast.plan = {"tag": welt.tick // welt.ticks_pro_tag, "tun": "gehen", "wo": ostufer.id,
                     "von": 7, "bis": 18, "arbeit": "keine"}
    simulation.laufen(12)
    a.beziehungen[str(b.id)] = {"zuneigung": 0.14, "vertrauen": -0.8, "notiz": "Beispieldaten"}
    b.beziehungen[str(a.id)] = {"zuneigung": 0.72, "vertrauen": 0.9, "notiz": "Beispieldaten"}
    welt.melde("gespraech", f"{a.name} und {b.name} sprechen am Ostufer über den Bau eines Hauses.",
               (a.id, b.id), beziehung=[{"von_name": a.name, "ueber_name": b.name, "von": a.id,
                                         "ueber": b.id, "vertrauen": -0.15, "zuneigung": 0}])
    speichern(welt, pfad)


def main() -> None:
    import uvicorn

    from eden.server.app import erstelle_app
    from eden.server.laufzeit import Laufzeit

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ohne-browser", action="store_true")
    parser.add_argument("--port", type=int, default=0, help="Standard: freier lokaler Port")
    parser.add_argument("--mit-3d", action="store_true", help="Auch den Windows-Export starten")
    args = parser.parse_args()
    client = Path(__file__).resolve().parents[1] / "godot/export/windows/Eden.exe"
    if args.mit_3d and not client.is_file():
        parser.error(f"Windows-Export fehlt: {client}")
    with tempfile.TemporaryDirectory(prefix="eden-demo-") as tmp, socket.socket() as sock:
        sock.bind(("127.0.0.1", args.port))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}/2d"
        pfad = Path(tmp) / "demo.db"
        beispielwelt(pfad)
        laufzeit = Laufzeit(pfad, tempo=0.2, pausiert=False)
        # Beim ersten WebGL-Start kann der Browser länger mit Shadern beschäftigt sein.
        server = uvicorn.Server(uvicorn.Config(
            erstelle_app(laufzeit), log_level="warning", ws_ping_timeout=90,
        ))
        print(f"Eden 2D · {url}\nBeispielwelt ohne KI. Mit Strg+C beenden.", flush=True)
        if not args.ohne_browser:
            threading.Timer(1, webbrowser.open, args=(url,)).start()
        prozess = None
        if args.mit_3d:
            prozess = subprocess.Popen([str(client), "--", f"--server=127.0.0.1:{sock.getsockname()[1]}"])
        try:
            server.run(sockets=[sock])
        finally:
            if prozess and prozess.poll() is None:
                prozess.terminate()
                prozess.wait()


if __name__ == "__main__":
    main()
