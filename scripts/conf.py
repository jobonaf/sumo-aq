# SPDX-License-Identifier: Apache-2.0
"""Lettura della configurazione. Cartella: variabile SUMO_AQ_CONFIG, altrimenti config/ del repo.
Nessun valore di riserva nel codice: se manca un dato lo script si ferma.
Da shell:  python scripts/conf.py <file_toml_senza_estensione> <sezione.chiave>   (le liste escono separate da spazi)"""
import csv, os, sys, tomllib
from pathlib import Path

DIR = Path(os.environ.get("SUMO_AQ_CONFIG") or Path(__file__).resolve().parent.parent / "config")
CATS = ("pc", "lcv", "hgv")


def path(name):
    p = DIR / name
    if not p.is_file(): sys.exit(f"manca il file di configurazione {p}")
    return p


def toml(name):
    with open(path(name + ".toml"), "rb") as f: return tomllib.load(f)


def get(name, key):
    v = toml(name)
    for k in key.split("."):
        if k not in v: sys.exit(f"manca '{key}' in {DIR / (name + '.toml')}")
        v = v[k]
    return v


def table(name):
    with open(path(name), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(l for l in f if not l.startswith("#")))


def profiles(day="base"):
    """(profili orari per categoria, quota oraria di viaggi auto casa->attrattore) del tipo di giorno."""
    rows = [r for r in table("profili_orari.csv") if r["tipo_giorno"] == day]
    prof, out = {}, []
    for c in CATS:
        rc = sorted((r for r in rows if r["categoria"] == c), key=lambda r: int(r["ora"]))
        if [int(r["ora"]) for r in rc] != list(range(24)): sys.exit(f"profili_orari.csv: servono le 24 ore per {day}/{c}")
        prof[c] = [float(r["quota"]) for r in rc]
        if c == "pc": out = [float(r["quota_andata"]) for r in rc]
    return prof, out


if __name__ == "__main__":
    v = get(sys.argv[1], sys.argv[2])
    print(" ".join(map(str, v)) if isinstance(v, list) else v)
