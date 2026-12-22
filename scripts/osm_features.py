# SPDX-License-Identifier: Apache-2.0
"""Funzioni comuni per ricavare produzione/attrazione di viaggi da dati OSM (edifici e usi del suolo).
Usate da domanda_oraria.py (dominio annidato, edifici) e domanda_esterna.py (dominio ampio, usi del suolo)."""
import json
import numpy as np
from pyproj import Transformer
from shapely.geometry import Polygon
from shapely.strtree import STRtree

# classi d'uso -> (produzione auto, attrazione auto, attrazione merci) per m2 di superficie utile
W = {"res": (1.0, .10, .05), "mix": (1.0, .30, .30), "com": (.15, 1.0, 1.0), "ind": (0.0, .6, 1.5), "pub": (0.0, 2.0, .10), "none": (0, .2, 0)}
LU = {"residential": "res", "commercial": "com", "retail": "com", "industrial": "ind", "education": "pub", "institutional": "pub", "civic": "pub"}
AM = {"school": "pub", "university": "pub", "college": "pub", "hospital": "pub", "kindergarten": "pub", "townhall": "pub",
      "library": "pub", "theatre": "pub", "marketplace": "com", "cinema": "com", "clinic": "pub"}
SKIP = {"hut", "shed", "garage", "garages", "roof", "service", "carport", "cabin", "greenhouse", "kiosk", "ruins"}
B2C = {"apartments": "res", "house": "res", "detached": "res", "semidetached_house": "res", "terrace": "res", "residential": "res",
       "dormitory": "res", "retail": "com", "commercial": "com", "supermarket": "com", "office": "com", "industrial": "ind",
       "warehouse": "ind", "school": "pub", "university": "pub", "hospital": "pub", "civic": "pub", "public": "pub",
       "kindergarten": "pub", "church": "none", "chapel": "none"}
LEVELS_LU = {"res": 2, "com": 2, "ind": 1, "pub": 2}      # piani assunti per un uso del suolo senza edifici


def projector(net, utm_zone=33):
    """lon/lat -> coordinate della rete SUMO (UTM + offset). utm_zone=33 vale per il FVG."""
    ox, oy = net.getLocationOffset()
    tr = Transformer.from_crs("EPSG:4326", f"EPSG:{32600 + utm_zone}", always_xy=True)
    def f(lon, lat):
        x, y = tr.transform(lon, lat); return x + ox, y + oy
    return f


def load_ways(path):
    """Vie con geometria da OSM XML (output di osm_data.py / register_extraction.py) o da JSON Overpass `out geom`."""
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
                ways.append({"type": "way", "tags": {t.get("k"): t.get("v") for t in el.iter("tag")}, "geometry": [nodes[r] for r in refs]})
            el.clear()
    return ways


def _poly(w, proj):
    xy = [proj(p["lon"], p["lat"]) for p in w["geometry"] if p]
    return Polygon(xy) if len(xy) >= 4 else None


def landuse_polygons(els, proj):
    """Poligoni di uso del suolo / servizi (non edifici) con classe: [(Polygon, classe)]"""
    out = []
    for w in els:
        t = w.get("tags", {})
        if "building" in t: continue
        c = LU.get(t.get("landuse")) or AM.get(t.get("amenity"))
        p = _poly(w, proj) if c else None
        if p is not None and p.is_valid: out.append((p, c))
    return out


def building_features(els, proj):
    """Per ogni edificio utile: centroide (coordinate rete), produzione, attrazione auto, attrazione merci (m2 di superficie utile x peso)."""
    zones = landuse_polygons(els, proj); zt = STRtree([z[0] for z in zones]) if zones else None
    def zone_of(pt):
        if zt is None: return None
        for i in zt.query(pt):
            if zones[i][0].contains(pt): return zones[i][1]
    pts, P, A, H = [], [], [], []
    for w in els:
        t = w.get("tags", {})
        if "building" not in t or t["building"] in SKIP: continue
        p = _poly(w, proj)
        if p is None or not p.is_valid or p.area < 25: continue
        c = B2C.get(t["building"]) or AM.get(t.get("amenity")) or ("com" if ("shop" in t or "office" in t) else None)
        if c is None: c = {"res": "res", "com": "com", "ind": "ind", "pub": "pub"}.get(zone_of(p.centroid), "mix")
        try: h = float(str(t.get("height", "0")).split()[0])
        except (ValueError, IndexError): h = 0
        lv = float(t["building:levels"]) if "building:levels" in t else (max(1, round(h / 3)) if h else 2)
        fa = p.area * lv; wp, wa, wh = W[c]
        pts.append((p.centroid.x, p.centroid.y)); P.append(fa * wp); A.append(fa * wa); H.append(fa * wh)
    return np.array(pts).reshape(-1, 2), np.array(P), np.array(A), np.array(H)


def landuse_features(els, proj, exclude=None):
    """Come building_features ma per poligoni di uso del suolo (dominio ampio, senza edifici)."""
    pts, P, A, H = [], [], [], []
    for p, c in landuse_polygons(els, proj):
        if exclude is not None and p.intersects(exclude):      # il dominio annidato e' gia' descritto dagli edifici: non contarlo due volte
            p = p.difference(exclude)
            if p.is_empty or p.area < 25: continue
        fa = p.area * LEVELS_LU.get(c, 1) * 0.35          # 0.35 = quota media di superficie coperta da edifici (ipotesi)
        wp, wa, wh = W[c]
        pts.append((p.representative_point().x, p.representative_point().y)); P.append(fa * wp); A.append(fa * wa); H.append(fa * wh)
    return np.array(pts).reshape(-1, 2), np.array(P), np.array(A), np.array(H)
