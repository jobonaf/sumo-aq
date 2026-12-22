# SPDX-License-Identifier: Apache-2.0
"""Funzioni comuni per ricavare produzione/attrazione di viaggi da dati OSM (edifici e usi del suolo).
Usate da domanda_oraria.py (dominio annidato, edifici) e domanda_esterna.py (dominio ampio, usi del suolo)."""
import json
import numpy as np
from pyproj import Transformer
from shapely.geometry import Polygon
from shapely.strtree import STRtree

import conf

_T = conf.toml("territorio")
W = {k: tuple(v) for k, v in _T["pesi"].items()}       # classe -> (produzione auto, attrazione auto, attrazione merci)
LU, AM, B2C = _T["landuse"], _T["amenity"], _T["building"]
SKIP = set(_T["edifici_esclusi"])
LEVELS_LU = _T["piani_usi_suolo"]
COVER, LEVELS_DEF, FLOOR_M, AREA_MIN = (_T[k] for k in ("copertura_usi_suolo", "piani_default", "altezza_piano_m", "area_minima_m2"))


def projector(net, utm_zone=None):
    """lon/lat -> coordinate della rete SUMO (UTM + offset). Fuso da config/simulazione.toml."""
    utm_zone = utm_zone or conf.get("simulazione", "geo.fuso_utm")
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


def building_features(els, proj, with_classes=False):
    """Per ogni edificio utile: centroide (coordinate rete), produzione, attrazione auto, attrazione merci (m2 di superficie utile x peso)."""
    zones = landuse_polygons(els, proj); zt = STRtree([z[0] for z in zones]) if zones else None
    def zone_of(pt):
        if zt is None: return None
        for i in zt.query(pt):
            if zones[i][0].contains(pt): return zones[i][1]
    pts, P, A, H, classes = [], [], [], [], []
    for w in els:
        t = w.get("tags", {})
        if "building" not in t or t["building"] in SKIP: continue
        p = _poly(w, proj)
        if p is None or not p.is_valid or p.area < AREA_MIN: continue
        c = B2C.get(t["building"]) or AM.get(t.get("amenity")) or ("com" if ("shop" in t or "office" in t) else None)
        if c is None: c = {"res": "res", "com": "com", "ind": "ind", "pub": "pub"}.get(zone_of(p.centroid), "mix")
        try: h = float(str(t.get("height", "0")).split()[0])
        except (ValueError, IndexError): h = 0
        lv = float(t["building:levels"]) if "building:levels" in t else (max(1, round(h / FLOOR_M)) if h else LEVELS_DEF)
        fa = p.area * lv; wp, wa, wh = W[c]
        pts.append((p.centroid.x, p.centroid.y)); P.append(fa * wp); A.append(fa * wa); H.append(fa * wh); classes.append(c)
    result = (np.array(pts).reshape(-1, 2), np.array(P), np.array(A), np.array(H))
    return result + (classes,) if with_classes else result


def landuse_features(els, proj, exclude=None, with_classes=False):
    """Come building_features ma per poligoni di uso del suolo (dominio ampio, senza edifici)."""
    pts, P, A, H, classes = [], [], [], [], []
    for p, c in landuse_polygons(els, proj):
        if exclude is not None and p.intersects(exclude):      # il dominio annidato e' gia' descritto dagli edifici: non contarlo due volte
            p = p.difference(exclude)
            if p.is_empty or p.area < AREA_MIN: continue
        fa = p.area * LEVELS_LU.get(c, 1) * COVER
        wp, wa, wh = W[c]
        pts.append((p.representative_point().x, p.representative_point().y)); P.append(fa * wp); A.append(fa * wa); H.append(fa * wh); classes.append(c)
    result = (np.array(pts).reshape(-1, 2), np.array(P), np.array(A), np.array(H))
    return result + (classes,) if with_classes else result
