#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Regione sintetica per provare la catena a domini innestati senza dati OSM reali.

ATTENZIONE: regione fittizia a griglia, senza alcuna relazione con luoghi reali. Le coordinate geografiche (46.0625 N, 13.2346 E)
sono state scelte solo perche' ricadono nel fuso UTM 33 usato dagli script.
Geometria (metri, origine al centro):
  - dominio ampio  : +-9 km. Griglia di arterie ogni 1500 m (x=0 e y=0 primarie, multipli di 3000 m secondarie, le altre
                     terziarie) piu' 4 diagonali secondarie fuori dal dominio annidato; nodi ogni 150 m, quindi
                     incroci condivisi fra le vie
  - dominio annidato: x in [-1650,1650], y in [-1050,1050]; dentro |x|<=1500, |y|<=900 reticolo locale di strade
                     residenziali ogni 150 m (collettori terziari a x=+-750, y=+-450), collegato alle arterie
  - semafori sugli incroci principali; edifici (con altezza) e usi del suolo coerenti con tre zone interne
    (centro misto, ovest residenziale, est industriale) e usi del suolo casuali nelle celle esterne
Scrive in <out>/: roads.osm, inner_objects.osm, outer_landuse.osm (stessa struttura delle estrazioni reali)
Uso: python scripts/make_synthetic_region.py --out data/synthetic/osm [--seed 7]"""
import argparse, math, sys
from pathlib import Path
from xml.sax.saxutils import quoteattr
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
from runlog import RunLog

LAT0, LON0 = 46.0625, 13.2346
KX = 111320 * math.cos(math.radians(LAT0)); KY = 111320
R = 9000; STEP = 150; GRID = 1500
INNER_X, INNER_Y = 1650, 1050          # dominio annidato
LOC_X, LOC_Y = 1500, 900               # estensione del reticolo locale


class Osm:
    def __init__(self, id0):
        self.nodes, self.ntags, self.ways, self.key, self.next, self.wid = {}, {}, [], {}, id0, id0 * 10

    def node(self, x, y, tags=None):
        k = (round(x, 1), round(y, 1))
        if k not in self.key:
            self.key[k] = self.next; self.nodes[self.next] = (LAT0 + y / KY, LON0 + x / KX); self.next += 1
        if tags: self.ntags.setdefault(self.key[k], {}).update(tags)
        return self.key[k]

    def way(self, pts, tags, closed=False):
        ids = [self.node(*p) for p in pts]
        if closed: ids.append(ids[0])
        self.wid += 1; self.ways.append((self.wid, ids, tags))

    def write(self, path, note):
        with open(path, "w", encoding="utf-8") as f:
            f.write('<?xml version="1.0" encoding="UTF-8"?>\n<osm version="0.6" generator="make_synthetic_region.py">\n')
            f.write(f'<note>{note}</note>\n<meta osm_base="SYNTHETIC"/>\n')
            used = {n for _, ids, _ in self.ways for n in ids}
            for nid in sorted(used):
                la, lo = self.nodes[nid]; t = self.ntags.get(nid)
                if t: f.write(f'<node id="{nid}" version="1" lat="{la:.7f}" lon="{lo:.7f}">' + "".join(f'<tag k={quoteattr(k)} v={quoteattr(v)}/>' for k, v in t.items()) + "</node>\n")
                else: f.write(f'<node id="{nid}" version="1" lat="{la:.7f}" lon="{lo:.7f}"/>\n')
            for wid, ids, tags in sorted(self.ways):
                f.write(f'<way id="{wid}" version="1">' + "".join(f'<nd ref="{n}"/>' for n in ids) +
                        "".join(f'<tag k={quoteattr(k)} v={quoteattr(v)}/>' for k, v in tags.items()) + "</way>\n")
            f.write("</osm>\n")


def line_pts(a, b, step=STEP):
    n = max(1, int(round(math.dist(a, b) / step)))
    return [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n + 1)]


def rect(cx, cy, w, h, ang=0):
    c, s = math.cos(ang), math.sin(ang)
    return [(cx + dx * c - dy * s, cy + dx * s + dy * c) for dx, dy in ((-w/2, -h/2), (w/2, -h/2), (w/2, h/2), (-w/2, h/2))]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True); ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    with RunLog("make_synthetic_region", params=vars(a)) as log:
        rng = np.random.default_rng(a.seed); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)

        # ---------------- strade ----------------
        roads = Osm(1_000_000)
        def cls(k):                                    # k = indice di griglia (coordinata/1500)
            return ("primary", 70, 2) if k == 0 else ("secondary", 60, 1) if k % 2 == 0 else ("tertiary", 50, 1)
        ks = range(-R // GRID, R // GRID + 1)
        for k in ks:
            hw, ms, ln = cls(k)
            for i in range(-R // GRID, R // GRID):
                seg = [(k * GRID, i * GRID), (k * GRID, (i + 1) * GRID)]
                roads.way(line_pts(*seg), {"highway": hw, "maxspeed": str(ms), "lanes": str(ln * 2), "name": f"Via Test V{k}"})
                seg = [(i * GRID, k * GRID), ((i + 1) * GRID, k * GRID)]
                roads.way(line_pts(*seg), {"highway": hw, "maxspeed": str(ms), "lanes": str(ln * 2), "name": f"Via Test H{k}"})
        for sx in (1, -1):                              # diagonali dai vertici del dominio annidato verso l'esterno
            for sy in (1, -1):
                for j in range(1, R // GRID):
                    p0, p1 = (sx * GRID * j, sy * GRID * j), (sx * GRID * (j + 1), sy * GRID * (j + 1))
                    roads.way(line_pts(p0, p1), {"highway": "secondary", "maxspeed": "60", "lanes": "2", "name": "Diagonale Test"})
        # reticolo locale
        for m in range(-LOC_X // STEP, LOC_X // STEP + 1):
            x = m * STEP
            if x % GRID != 0:
                hw, ms = ("tertiary", 40) if abs(x) == 750 else ("residential", 30)
                for n in range(-LOC_Y // STEP, LOC_Y // STEP):
                    roads.way(line_pts((x, n * STEP), (x, (n + 1) * STEP), STEP), {"highway": hw, "maxspeed": str(ms), "name": f"Via Locale V{m}"})
        for n in range(-LOC_Y // STEP, LOC_Y // STEP + 1):
            y = n * STEP
            if y != 0:
                hw, ms = ("tertiary", 40) if abs(y) == 450 else ("residential", 30)
                for m in range(-LOC_X // STEP, LOC_X // STEP):
                    roads.way(line_pts((m * STEP, y), ((m + 1) * STEP, y), STEP), {"highway": hw, "maxspeed": str(ms), "name": f"Via Locale H{n}"})
        sig = [(0, 0), (1500, 0), (-1500, 0), (0, 1500), (0, -1500), (3000, 0), (-3000, 0), (0, 3000), (0, -3000), (750, 0), (-750, 0),
               (0, 450), (0, -450), (1500, 1500), (-1500, -1500), (1500, -1500), (-1500, 1500), (3000, 3000), (-3000, -3000)]
        for p in sig: roads.node(*p, tags={"highway": "traffic_signals"})
        roads.write(out / "roads.osm", "DATI SINTETICI generati da make_synthetic_region.py - non sono dati OpenStreetMap")
        log.info("strade: %d vie, %d nodi, %d semafori", len(roads.ways), len({n for _, i, _ in roads.ways for n in i}), len(sig))

        # ---------------- edifici e usi del suolo nel dominio annidato ----------------
        obj = Osm(3_000_000)
        n_b = 0
        for m in range(-LOC_X // STEP, LOC_X // STEP):
            for n in range(-LOC_Y // STEP, LOC_Y // STEP):
                x0, y0 = m * STEP, n * STEP
                if x0 in (-GRID, 0) or x0 + STEP in (0, GRID) or y0 == 0 or y0 + STEP == 0:     # lascia libere le fasce delle arterie
                    pass
                cx, cy = x0 + STEP / 2, y0 + STEP / 2
                zone = "centro" if abs(cx) < 450 and abs(cy) < 300 else "est" if cx > 900 else "ovest"
                for _ in range(int(rng.integers(3, 7))):
                    px, py = x0 + rng.uniform(22, STEP - 22), y0 + rng.uniform(22, STEP - 22)
                    w, h = rng.uniform(10, 26), rng.uniform(10, 26); r = rng.random()
                    if zone == "centro":
                        b, lv = (("apartments", rng.integers(4, 7)) if r < .4 else ("retail", 2) if r < .7 else ("office", rng.integers(3, 6)) if r < .9 else ("yes", 3))
                    elif zone == "est":
                        b, lv = (("industrial", 1) if r < .35 else ("warehouse", 1) if r < .6 else ("commercial", 2) if r < .8 else ("yes", 1))
                        w, h = w * 1.8, h * 1.8
                    else:
                        b, lv = (("house", rng.integers(1, 3)) if r < .6 else ("apartments", rng.integers(3, 6)) if r < .9 else ("yes", 2))
                    tags = {"building": b, "height": f"{int(lv) * 3}", "building:levels": str(int(lv))}
                    obj.way(rect(px, py, w, h), tags, closed=False)
                    n_b += 1
        for (cx, cy, kind) in ((-525, 225, {"building": "school", "amenity": "school", "name": "Scuola Test"}),
                                (825, 375, {"building": "hospital", "amenity": "hospital", "name": "Ospedale Test"})):
            obj.way(rect(cx, cy, 70, 50), {**kind, "height": "12", "building:levels": "4"})
        for (x0, x1, lu) in ((-LOC_X, -450, "residential"), (-450, 450, "commercial"), (450, 900, "residential"), (900, LOC_X, "industrial")):
            obj.way([(x0 + 5, -LOC_Y + 5), (x1 - 5, -LOC_Y + 5), (x1 - 5, LOC_Y - 5), (x0 + 5, LOC_Y - 5)], {"landuse": lu}, closed=False)
        # le poligonali devono essere chiuse: richiudo ripetendo il primo nodo
        obj.ways = [(w, ids if ids[0] == ids[-1] else ids + [ids[0]], t) for w, ids, t in obj.ways]
        obj.write(out / "inner_objects.osm", "DATI SINTETICI - edifici e usi del suolo del dominio annidato")
        log.info("edifici nel dominio annidato: %d (+ scuola, ospedale, 4 usi del suolo)", n_b)

        # ---------------- usi del suolo nel dominio ampio (fuori dal dominio annidato) ----------------
        outer = Osm(5_000_000); n_lu = {}
        for i in range(-R // GRID, R // GRID):
            for j in range(-R // GRID, R // GRID):
                x0, y0 = i * GRID, j * GRID
                if x0 < INNER_X and x0 + GRID > -INNER_X and y0 < INNER_Y and y0 + GRID > -INNER_Y: continue
                d = math.hypot(x0 + GRID / 2, y0 + GRID / 2); r = rng.random()
                p_res, p_com, p_ind = (.55, .12, .13) if d < 5000 else (.35, .05, .12)
                lu = "residential" if r < p_res else "commercial" if r < p_res + p_com else "industrial" if r < p_res + p_com + p_ind else None
                if lu:
                    m = 100
                    outer.way([(x0 + m, y0 + m), (x0 + GRID - m, y0 + m), (x0 + GRID - m, y0 + GRID - m), (x0 + m, y0 + GRID - m)], {"landuse": lu}, closed=False); n_lu[lu] = n_lu.get(lu, 0) + 1
        outer.ways = [(w, ids + [ids[0]], t) for w, ids, t in outer.ways]
        outer.write(out / "outer_landuse.osm", "DATI SINTETICI - usi del suolo del dominio ampio")
        log.info("usi del suolo esterni: %s", n_lu)
        import json
        bb = [LON0 - INNER_X / KX, LAT0 - INNER_Y / KY, LON0 + INNER_X / KX, LAT0 + INNER_Y / KY]
        (out / "domains.json").write_text(json.dumps({"inner_bbox_WSEN": [round(v, 6) for v in bb],
            "outer_halfwidth_m": R, "note": "dati sintetici"}, indent=2))
        for f in ("roads.osm", "inner_objects.osm", "outer_landuse.osm", "domains.json"): log.output(out / f)


if __name__ == "__main__":
    main()
