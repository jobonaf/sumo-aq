# SPDX-License-Identifier: Apache-2.0
"""Domanda di traffico sintetica da edifici OSM (modello gravitazionale a un vincolo, solo auto).
 - produzione P (origini, ora di punta del mattino) ~ superficie utile residenziale
 - attrazione A (destinazioni) ~ superficie utile non residenziale pesata per uso
 - destinazione ~ A * exp(-distanza/BETA); quota EXT di viaggi con un estremo sul bordo del dominio
Uso: python domanda_edifici.py <inner_objects.osm | overpass.json> <net.xml> <trips.xml> [N] [EXT] [BETA_m]"""
import sys, json, numpy as np, sumolib
from shapely.geometry import Polygon, Point
from shapely.strtree import STRtree
from pyproj import Transformer

JSON, NET, OUT = sys.argv[1:4]
N = int(sys.argv[4]) if len(sys.argv) > 4 else 1500
EXT = float(sys.argv[5]) if len(sys.argv) > 5 else 0.2
BETA = float(sys.argv[6]) if len(sys.argv) > 6 else 1200.0
rng = np.random.default_rng(42)

net = sumolib.net.readNet(NET); ox, oy = net.getLocationOffset()
tr = Transformer.from_crs("EPSG:4326", "EPSG:32633", always_xy=True)
def poly(w):
    xy = [tr.transform(p["lon"], p["lat"]) for p in w["geometry"] if p]
    return Polygon([(x + ox, y + oy) for x, y in xy]) if len(xy) >= 4 else None

def load_ways(path):
    """Legge vie con geometria da OSM XML (output di osm_data.py) o da JSON Overpass `out geom`."""
    if str(path).endswith(".json"):
        return [e for e in json.load(open(path))["elements"] if e["type"] == "way" and "geometry" in e]
    import xml.etree.ElementTree as ET
    nodes, ways = {}, []
    for _, el in ET.iterparse(path):
        if el.tag == "node":
            nodes[el.get("id")] = {"lat": float(el.get("lat")), "lon": float(el.get("lon"))}; el.clear()
        elif el.tag == "way":
            refs = [n.get("ref") for n in el.iter("nd")]
            if all(r in nodes for r in refs):
                ways.append({"type": "way", "tags": {t.get("k"): t.get("v") for t in el.iter("tag")},
                             "geometry": [nodes[r] for r in refs]})
            el.clear()
    return ways
els = load_ways(JSON)
# uso del suolo (landuse e amenity poligonali) -> classe
LU = {"residential": "res", "commercial": "com", "retail": "com", "industrial": "ind", "education": "pub",
      "institutional": "pub", "civic": "pub", "construction": None}
AM = {"school": "pub", "university": "pub", "college": "pub", "hospital": "pub", "kindergarten": "pub",
      "townhall": "pub", "library": "pub", "theatre": "pub", "marketplace": "com", "cinema": "com", "clinic": "pub"}
zones = []
for w in els:
    t = w.get("tags", {}); c = None
    if "building" not in t:
        c = LU.get(t.get("landuse")) or AM.get(t.get("amenity"))
    if c:
        p = poly(w)
        if p is not None and p.is_valid: zones.append((p, c))
zt = STRtree([z[0] for z in zones])
def zone_of(pt):
    for i in zt.query(pt):
        if zones[i][0].contains(pt): return zones[i][1]
SKIP = {"hut", "shed", "garage", "garages", "roof", "service", "carport", "cabin", "greenhouse", "kiosk", "ruins"}
B2C = {"apartments": "res", "house": "res", "detached": "res", "semidetached_house": "res", "terrace": "res",
       "residential": "res", "dormitory": "res", "retail": "com", "commercial": "com", "supermarket": "com", "office": "com",
       "industrial": "ind", "warehouse": "ind", "school": "pub", "university": "pub", "hospital": "pub",
       "civic": "pub", "public": "pub", "kindergarten": "pub", "church": "none", "chapel": "none"}
#            (produzione, attrazione) per m2 di superficie utile
W = {"res": (1.0, 0.10), "mix": (1.0, 0.30), "com": (0.15, 1.0), "ind": (0.0, 0.6), "pub": (0.0, 2.0), "none": (0, 0.2)}

pts, P, A = [], [], []
for w in els:
    t = w.get("tags", {})
    if "building" not in t or t["building"] in SKIP: continue
    p = poly(w)
    if p is None or not p.is_valid or p.area < 25: continue
    c = B2C.get(t["building"]) or AM.get(t.get("amenity")) or ("com" if ("shop" in t or "office" in t) else None)
    if c is None:
        c = {"res": "res", "com": "com", "ind": "ind", "pub": "pub"}.get(zone_of(p.centroid), "mix")
    try: h = float(str(t.get("height", "0")).split()[0])
    except (ValueError, IndexError): h = 0
    lv = float(t["building:levels"]) if "building:levels" in t else (max(1, round(h / 3)) if h else 2)
    fa = p.area * lv; wp, wa = W[c]
    pts.append((p.centroid.x, p.centroid.y)); P.append(fa * wp); A.append(fa * wa)
pts, P, A = np.array(pts), np.array(P), np.array(A)
print(f"edifici usati: {len(pts)}  (P tot {P.sum()/1e3:.0f}k m2, A tot {A.sum()/1e3:.0f}k m2)")

# aggancio all'arco carrabile piu' vicino (preferendo strade <= 50 km/h)
def snap(x, y):
    cand = [(d, e) for e, d in net.getNeighboringEdges(x, y, 100) if e.getID() in ix]
    if not cand: return None
    slow = [c for c in cand if c[1].getSpeed() <= 14.0]
    return min(slow or cand, key=lambda c: c[0])[1].getID()
def reach(starts, nxt):
    seen, st = set(starts), list(starts)
    while st:
        for m in nxt(st.pop()):
            if m not in seen: seen.add(m); st.append(m)
    return seen
pas = [e for e in net.getEdges() if e.getFunction() == "" and e.allows("passenger")]
out = lambda e: [m for m in e.getOutgoing() if m.allows("passenger") and m.getFunction() == ""]
inc = lambda e: [m for m in e.getIncoming() if m.allows("passenger") and m.getFunction() == ""]
best = set()
for e in pas:                      # SCC piu' grande: intersezione raggiungibili avanti/indietro, a partire da archi non ancora visti
    if e in best: continue
    c = reach([e], out) & reach([e], inc)
    if len(c) > len(best): best = c
fwd, bwd = reach(best, out), reach(best, inc)   # archi raggiungibili dalla SCC / che raggiungono la SCC
print(f"archi carrabili {len(pas)}; nella componente fortemente connessa {len(best)}")
ids = [e.getID() for e in pas if e in best]
ix = {i: k for k, i in enumerate(ids)}
Pe, Ae = np.zeros(len(ids)), np.zeros(len(ids))
xy = np.zeros((len(ids), 2))
for i in ids: xy[ix[i]] = np.mean(net.getEdge(i).getShape(), axis=0)
for (x, y), p, a in zip(pts, P, A):
    e = snap(x, y)
    if e: Pe[ix[e]] += p; Ae[ix[e]] += a

# archi di bordo: nodo iniziale (ingresso) o finale (uscita) entro 80 m dal bordo del dominio
(xmin, ymin), (xmax, ymax) = net.getBBoxXY()
def near_border(pos, m=80): return min(pos[0] - xmin, xmax - pos[0], pos[1] - ymin, ymax - pos[1]) < m
wimp = lambda e: e.getLaneNumber() * e.getSpeed()
ent = [e for e in pas if e in bwd and near_border(e.getFromNode().getCoord())]
ext = [e for e in pas if e in fwd and near_border(e.getToNode().getCoord())]
we = np.array([wimp(e) for e in ent]); wx = np.array([wimp(e) for e in ext])
print("archi di ingresso:", len(ent), " di uscita:", len(ext))

trips = []
n_ext = int(N * EXT); n_int = N - n_ext
def pick_dest(o):
    d = np.hypot(*(xy - xy[o]).T); w = Ae * np.exp(-d / BETA); w[o] = 0
    return rng.choice(len(ids), p=w / w.sum())
for _ in range(n_int):
    o = rng.choice(len(ids), p=Pe / Pe.sum()); trips.append((ids[o], ids[pick_dest(o)]))
for k in range(n_ext):
    if k % 2 == 0:   # ingresso: da bordo a una destinazione ~ A
        e = rng.choice(ent, p=we / we.sum())
        trips.append((e.getID(), ids[rng.choice(len(ids), p=Ae / Ae.sum())]))
    else:            # uscita: da un'origine ~ P a un arco di bordo
        o = rng.choice(len(ids), p=Pe / Pe.sum()); e = rng.choice(ext, p=wx / wx.sum())
        trips.append((ids[o], e.getID()))
deps = np.sort(rng.uniform(0, 3600, N))
with open(OUT, "w") as f:
    f.write("<routes>\n")
    for k, ((o, d), t) in enumerate(zip(trips, deps)):
        f.write(f'  <trip id="{k}" depart="{t:.2f}" from="{o}" to="{d}"/>\n')
    f.write("</routes>\n")
def pos(i): return xy[ix[i]] if i in ix else np.mean(net.getEdge(i).getShape(), axis=0)
dist = [np.hypot(*(pos(o) - pos(d))) for o, d in trips]
print(f"viaggi: {N}  (interni {n_int}, di bordo {n_ext});  distanza in linea d'aria mediana {np.median(dist):.0f} m")
