#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Scarica una query Overpass provando piu' server in sequenza, e la registra (data/raw + MANIFEST + log).

  python scripts/overpass_fetch.py queries/01_outer_roads.overpassql [--name 01_outer_roads] [--endpoints URL,URL,...]
  python scripts/overpass_fetch.py queries/01_outer_roads.overpassql --print-url   # stampa l'indirizzo da incollare nel browser

Per ogni server: invia la query, scarta le risposte di errore (429, 5xx, pagine HTML, XML con <remark> di timeout o memoria esaurita)
e passa al server successivo, con una pausa fra i tentativi. Al primo risultato valido salva data/raw/<name>.osm e lo registra con
register_extraction.py. La bbox per la registrazione si legge dalla query ([bbox:sud,ovest,nord,est]).
I server predefiniti vengono da appunti d'uso; la loro disponibilita' non e' garantita e vale la politica d'uso di ciascuno."""
import argparse, re, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from runlog import RunLog

ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
    "https://z.overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://api.openstreetmap.fr/oapi/interpreter",
]


def bbox_wsen(query):
    m = re.search(r"\[bbox:\s*([-\d.]+)\s*,\s*([-\d.]+)\s*,\s*([-\d.]+)\s*,\s*([-\d.]+)\s*\]", query)
    if not m: sys.exit("bbox non trovata nella query: usa [bbox:sud,ovest,nord,est] oppure passa --bbox W,S,E,N")
    s, w, n, e = m.groups(); return f"{w},{s},{e},{n}"


def fetch(url, query, timeout):
    req = urllib.request.Request(url, data=query.encode("utf-8"), headers={"Content-Type": "text/plain", "User-Agent": "sumo-aq/overpass_fetch"})
    with urllib.request.urlopen(req, timeout=timeout) as r: return r.read()


def check(body):
    """None se XML OSM completo con nodi e vie; altrimenti motivo dello scarto."""
    import xml.etree.ElementTree as ET

    try:
        root = ET.fromstring(body)
    except ET.ParseError as e:
        return f"XML non valido: {e}"

    if root.tag != "osm":
        return "radice XML diversa da osm"

    remarks = root.findall("remark")
    for remark in remarks:
        if remark.text:
            return "remark Overpass: " + " ".join(remark.text.split())[:160]

    nodes = len(root.findall("node"))
    ways = len(root.findall("way"))

    if nodes == 0 or ways == 0:
        return f"estrazione vuota: {nodes} nodi, {ways} vie"

    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("query"); ap.add_argument("--name"); ap.add_argument("--bbox", help="W,S,E,N (default: letta dalla query)")
    ap.add_argument("--endpoints", help="server separati da virgola (default: elenco interno)")
    ap.add_argument("--rounds", type=int, default=2, help="quante volte provare l'intero elenco"); ap.add_argument("--wait", type=float, default=10, help="pausa fra tentativi, s")
    ap.add_argument("--raw-dir", default="data/raw"); ap.add_argument("--print-url", action="store_true")
    ap.add_argument("--no-register", action="store_true")
    a = ap.parse_args()
    qpath = Path(a.query); query = qpath.read_text(encoding="utf-8"); name = a.name or qpath.stem
    eps = [e.strip() for e in a.endpoints.split(",")] if a.endpoints else ENDPOINTS
    clean = "\n".join(l for l in query.splitlines() if not l.strip().startswith("//"))     # senza commenti: meno rumore nell'URL
    if a.print_url:
        print(eps[0] + "?data=" + urllib.parse.quote(clean.strip(), safe="")); return
    tmo = int(re.search(r"\[timeout:(\d+)\]", query).group(1)) if re.search(r"\[timeout:(\d+)\]", query) else 180
    with RunLog("overpass_fetch", params=vars(a), inputs=[qpath]) as log:
        raw = Path(a.raw_dir); raw.mkdir(parents=True, exist_ok=True); out = raw / f"{name}.osm"; tries = 0
        for rnd in range(a.rounds):
            for ep in eps:
                tries += 1; log.info("tentativo %d: %s", tries, ep)
                try:
                    body = fetch(ep, clean, tmo + 60); why = check(body)
                except urllib.error.HTTPError as e: body, why = None, f"HTTP {e.code}"
                except Exception as e: body, why = None, f"{type(e).__name__}: {e}"
                if why is None:
                    out.write_bytes(body); log.info("risposta valida da %s (%d byte)", ep, len(body)); log.output(out)
                    if a.no_register: return
                    cmd = [sys.executable, str(Path(__file__).parent / "register_extraction.py"), str(out), "--name", name, "--query", str(qpath),
                           "--bbox", a.bbox or bbox_wsen(query), "--server", ep, "--raw-dir", str(raw)]
                    log.info("registro: %s", " ".join(cmd[1:])); rc = subprocess.run(cmd).returncode
                    if rc != 0: sys.exit(rc)
                    return
                log.warn("scartato (%s)", why); time.sleep(a.wait)
        log.warn("nessun server ha dato una risposta valida dopo %d tentativi", tries)
        sys.exit("nessuna risposta valida: riprova piu' tardi, cambia server (--endpoints) o dividi la bbox (docs/estrazioni_overpass.md)")


if __name__ == "__main__":
    main()
