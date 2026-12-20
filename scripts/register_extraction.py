#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Registra un'estrazione OSM manuale (overpass-turbo o altro) in data/raw/ con i dati di tracciabilita'.

  python scripts/register_extraction.py FILE.osm --name 01_outer_roads --query query.txt \\
         --bbox W,S,E,N [--server URL] [--note "testo"]

Fa: controlla che il file non sia incompleto (Overpass scrive un <remark> se la query va in timeout o
esaurisce la memoria), legge dall'intestazione la data dei dati (osm_base) e il generatore, conta gli
elementi (nodi, vie, relazioni, semafori), verifica che la bbox dei dati sia coerente con quella richiesta,
copia file e query in data/raw/<name>.osm e <name>.query.txt, aggiunge una riga a data/raw/MANIFEST.tsv
e scrive il log dell'esecuzione in logs/. Esce con codice 1 se l'estrazione e' incompleta."""
import argparse, re, shutil, sys, xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from runlog import RunLog, sha256

MANIFEST_COLS = ["name", "registrata_utc", "osm_base", "generatore", "server", "bbox_richiesta", "bbox_dati", "nodi", "vie", "relazioni",
                 "semafori", "bytes", "sha256", "file", "query", "note"]


def scan(path):
    head = open(path, "rb").read(4000).decode("utf-8", "replace")
    base = re.search(r'osm_base="([^"]+)"', head); gen = re.search(r'generator="([^"]+)"', head)
    n = {"node": 0, "way": 0, "relation": 0}; sig = 0; remarks = []
    lat, lon = [], []
    for _, el in ET.iterparse(path):
        t = el.tag
        if t == "node":
            n["node"] += 1; lat.append(float(el.get("lat"))); lon.append(float(el.get("lon")))
            if any(c.get("k") == "highway" and c.get("v") == "traffic_signals" for c in el.iter("tag")): sig += 1
            el.clear()
        elif t in ("way", "relation"): n[t] += 1; el.clear()
        elif t == "remark": remarks.append((el.text or "").strip())
    bbox = (min(lon), min(lat), max(lon), max(lat)) if lat else None
    return dict(osm_base=base.group(1) if base else "", generatore=gen.group(1) if gen else "", counts=n, semafori=sig,
                remarks=remarks, bbox=bbox)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file"); ap.add_argument("--name", required=True); ap.add_argument("--query", required=True)
    ap.add_argument("--bbox", required=True, help="W,S,E,N della query"); ap.add_argument("--server", default="")
    ap.add_argument("--note", default=""); ap.add_argument("--raw-dir", default="data/raw")
    a = ap.parse_args()
    with RunLog("register_extraction", params=vars(a), inputs=[a.file, a.query]) as log:
        s = scan(a.file)
        log.info("osm_base=%s generatore=%s conteggi=%s semafori=%s", s["osm_base"], s["generatore"], s["counts"], s["semafori"])
        bad = [r for r in s["remarks"] if re.search(r"error|timed out|out of memory|exceeded", r, re.I)]
        if bad:
            log.warn("ESTRAZIONE INCOMPLETA: %s", bad); print("ESTRAZIONE INCOMPLETA:", *bad, sep="\n  ", file=sys.stderr); sys.exit(1)
        if s["counts"]["node"] == 0 or s["counts"]["way"] == 0:
            log.warn("file senza nodi o senza vie"); sys.exit(1)
        W, S, E, N = map(float, a.bbox.split(","))
        bx = s["bbox"]
        # le vie possono sporgere dalla bbox (strade intere): segnalo solo se i dati non coprono la bbox richiesta
        if bx and (bx[0] > W + 0.02 or bx[1] > S + 0.02 or bx[2] < E - 0.02 or bx[3] < N - 0.02):
            log.warn("i dati non coprono tutta la bbox richiesta: dati=%s richiesta=%s", bx, (W, S, E, N))
        if not s["osm_base"]: log.warn("manca osm_base nell'intestazione: data dei dati non documentata")
        raw = Path(a.raw_dir); raw.mkdir(parents=True, exist_ok=True)
        dst, qdst = raw / f"{a.name}.osm", raw / f"{a.name}.query.txt"
        if Path(a.file).resolve() != dst.resolve(): shutil.copyfile(a.file, dst)
        shutil.copyfile(a.query, qdst)
        row = dict(name=a.name, registrata_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), osm_base=s["osm_base"],
                   generatore=s["generatore"], server=a.server, bbox_richiesta=a.bbox,
                   bbox_dati=",".join(f"{v:.4f}" for v in bx) if bx else "", nodi=s["counts"]["node"], vie=s["counts"]["way"],
                   relazioni=s["counts"]["relation"], semafori=s["semafori"], bytes=dst.stat().st_size, sha256=sha256(dst),
                   file=str(dst), query=str(qdst), note=a.note)
        man = raw / "MANIFEST.tsv"; new = not man.exists()
        with open(man, "a", encoding="utf-8") as f:
            if new: f.write("\t".join(MANIFEST_COLS) + "\n")
            f.write("\t".join(str(row[c]).replace("\t", " ").replace("\n", " ") for c in MANIFEST_COLS) + "\n")
        log.output(dst); log.output(qdst); log.output(man)
        print(f"registrata {a.name}: {row['nodi']} nodi, {row['vie']} vie, {row['semafori']} semafori, dati OSM del {row['osm_base'] or 'n/d'}")


if __name__ == "__main__":
    main()
