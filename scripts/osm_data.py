#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Acquisizione dati OSM locale e riproducibile (nessuna dipendenza da Overpass).

  1. scarica (una volta, con ripresa e verifica md5) l'estratto regionale Geofabrik in cache;
  2. ritaglia con `osmium` il dominio ampio (solo arterie) e quello annidato (tutto il dettaglio);
  3. scrive i file per le fasi successive in out_dir:
       roads.osm          rete per netconvert: arterie del dominio ampio + tutte le strade del dominio piccolo
                          (XML con i tag dei nodi, quindi semafori e attraversamenti ci sono)
       inner_objects.osm  edifici, servizi, negozi, uffici, usi del suolo del dominio piccolo (domanda locale)
       outer_landuse.osm  usi del suolo del dominio ampio (domanda aggregata)
Requisiti: `osmium` (osmium-tool; conda-forge: `conda install -c conda-forge osmium-tool`) e Python >= 3.11.
Uso:  python scripts/osm_data.py config/domains.toml [--pbf file.osm.pbf] [--force]"""
import argparse, hashlib, shutil, subprocess, sys, time, tomllib, urllib.request, urllib.error
from pathlib import Path


def run(cmd):
    print("+", " ".join(map(str, cmd)), flush=True)
    subprocess.run(list(map(str, cmd)), check=True)


def md5(path, chunk=1 << 22):
    h = hashlib.md5()
    with open(path, "rb") as f:
        while b := f.read(chunk): h.update(b)
    return h.hexdigest()


def download(url, dest, retries=5):
    """Scarico con ripresa (Range) e verifica md5 dal file <url>.md5 pubblicato da Geofabrik."""
    dest = Path(dest); part = dest.with_suffix(dest.suffix + ".part")
    try:
        expected = urllib.request.urlopen(url + ".md5", timeout=60).read().decode().split()[0]
    except Exception as e:
        expected = None; print(f"! md5 non disponibile ({e}): salto la verifica")
    for attempt in range(1, retries + 1):
        try:
            have = part.stat().st_size if part.exists() else 0
            req = urllib.request.Request(url, headers={"Range": f"bytes={have}-"} if have else {})
            with urllib.request.urlopen(req, timeout=60) as r, open(part, "ab" if have and r.status == 206 else "wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)
            break
        except urllib.error.HTTPError as e:
            if e.code == 416: break                       # gia' completo
            print(f"! tentativo {attempt}: {e}")
        except Exception as e:
            print(f"! tentativo {attempt}: {e}")
        if attempt == retries: sys.exit("download fallito: scarica a mano il file e usa --pbf")
        time.sleep(min(2 ** attempt, 30))
    if expected and md5(part) != expected:
        part.unlink(); sys.exit("md5 non corrispondente: file scartato, rilancia")
    part.rename(dest)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("config"); ap.add_argument("--pbf", help="usa un PBF locale invece di scaricarlo")
    ap.add_argument("--force", action="store_true", help="rigenera anche se i file esistono")
    a = ap.parse_args()
    if not shutil.which("osmium"):
        sys.exit("manca `osmium`: conda install -c conda-forge osmium-tool  (oppure apt/brew install osmium-tool)")
    cfg = tomllib.load(open(a.config, "rb"))
    cache, out = Path(cfg["source"]["cache_dir"]), Path(cfg["source"]["out_dir"])
    cache.mkdir(parents=True, exist_ok=True); out.mkdir(parents=True, exist_ok=True)

    pbf = Path(a.pbf) if a.pbf else cache / Path(cfg["source"]["url"]).name
    if not pbf.exists():
        print(f"scarico {cfg['source']['url']} -> {pbf}"); download(cfg["source"]["url"], pbf)
    final = [out / n for n in ("roads.osm", "inner_objects.osm", "outer_landuse.osm")]
    if all(p.exists() for p in final) and not a.force:
        print("file gia' presenti (usa --force per rigenerarli):", *map(str, final)); return

    tmp = out / "tmp"; tmp.mkdir(exist_ok=True)
    bb = lambda d: ",".join(map(str, cfg[d]["bbox"]))
    ow = ["--overwrite"]
    # complete_ways: le strade a cavallo del bordo restano intere (la rete non si interrompe nel vuoto)
    for d in ("outer", "inner"):
        run(["osmium", "extract", "-b", bb(d), "--strategy", "complete_ways", pbf, "-o", tmp / f"{d}.osm.pbf", *ow])
    o, i = cfg["outer"], cfg["inner"]
    run(["osmium", "tags-filter", tmp / "outer.osm.pbf", f"w/highway={o['highway']}", "-o", tmp / "roads_outer.osm.pbf", *ow])
    run(["osmium", "tags-filter", tmp / "outer.osm.pbf", f"w/landuse={o['landuse']}", "-o", tmp / "landuse_outer.osm.pbf", *ow])
    run(["osmium", "tags-filter", tmp / "inner.osm.pbf", "w/highway", "-o", tmp / "roads_inner.osm.pbf", *ow])
    run(["osmium", "tags-filter", tmp / "inner.osm.pbf", "w/building", "w/amenity", "w/shop", "w/office", "w/landuse",
         "-o", tmp / "objects_inner.osm.pbf", *ow])
    run(["osmium", "merge", tmp / "roads_outer.osm.pbf", tmp / "roads_inner.osm.pbf", "-o", tmp / "roads.osm.pbf", *ow])
    for src, dst in ((tmp / "roads.osm.pbf", out / "roads.osm"), (tmp / "objects_inner.osm.pbf", out / "inner_objects.osm"),
                     (tmp / "landuse_outer.osm.pbf", out / "outer_landuse.osm")):
        run(["osmium", "cat", src, "-o", dst, *ow])
    shutil.rmtree(tmp)
    for p in final: print(f"{p}  {p.stat().st_size/1e6:.1f} MB")


if __name__ == "__main__":
    main()
