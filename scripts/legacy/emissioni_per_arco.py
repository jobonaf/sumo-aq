# SPDX-License-Identifier: Apache-2.0
"""Aggrega le emissioni per arco di SUMO (edgeData), con maschera delle fasce di bordo del dominio.
Uso: python emissioni_per_arco.py <net.xml> <edgedata_emis.xml> <cartella_out> [buffer_m=300] [titolo]
Le statistiche e i colori della mappa riguardano solo gli archi il cui punto medio e' a piu' di buffer_m dal bordo."""
import sys, xml.etree.ElementTree as ET
import pandas as pd, geopandas as gpd, sumolib
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from shapely.geometry import LineString, box
from pyproj import Transformer
NET, EMIS, OUT = sys.argv[1], sys.argv[2], sys.argv[3].rstrip("/") + "/"
BUF = float(sys.argv[4]) if len(sys.argv) > 4 else 300.0
TITLE = sys.argv[5] if len(sys.argv) > 5 else ""
POLL = ["NOx", "PMx", "CO2", "CO", "HC", "fuel"]                      # SUMO: mg per intervallo

rows = []
for iv in ET.parse(EMIS).getroot().iter("interval"):
    for e in iv.iter("edge"):
        rows.append({"edge": e.get("id"), **{p: float(e.get(f"{p}_abs", 0)) for p in POLL}})
df = pd.DataFrame(rows).groupby("edge", as_index=False).sum()

net = sumolib.net.readNet(NET); ox, oy = net.getLocationOffset()
(x0, y0), (x1, y1) = net.getBBoxXY()
core_net = box(x0 + BUF, y0 + BUF, x1 - BUF, y1 - BUF)                 # nucleo "non sensibile al bordo", coordinate di rete
tr = Transformer.from_crs("+proj=utm +zone=33 +ellps=WGS84 +units=m +no_defs", "EPSG:4326", always_xy=True)
from shapely.geometry import Point
geom, L, nm, way, hwy, spd, incore = [], [], [], [], [], [], []
for ed in df.edge:
    e = net.getEdge(ed); sh = LineString(e.getShape())
    incore.append(core_net.contains(sh.interpolate(0.5, normalized=True)))
    lon, lat = tr.transform(*zip(*[(x - ox, y - oy) for x, y in e.getShape()]))
    geom.append(LineString(zip(lon, lat))); L.append(e.getLength()); nm.append(e.getName())
    way.append((e.getParam("origId") or "").split("#")[0].lstrip("-")); hwy.append(e.getType().split(".")[-1])
    spd.append(round(e.getSpeed() * 3.6))
df["length_m"], df["nome"], df["osm_way"], df["highway"], df["vmax_kmh"], df["in_core"] = L, nm, way, hwy, spd, incore
for p in POLL:
    df[f"{p}_g"] = df[p] / 1000.0; df[f"{p}_g_per_km"] = df[f"{p}_g"] / (df.length_m / 1000.0)
df = df.drop(columns=POLL)
g = gpd.GeoDataFrame(df, geometry=geom, crs="EPSG:4326")
g.drop(columns="geometry").to_csv(OUT + "emissioni_per_arco.csv", index=False)
g.to_file(OUT + "emissioni_per_arco.gpkg", layer="archi", driver="GPKG")

gm = g.to_crs(32633)
core_utm = box(x0 + BUF - ox, y0 + BUF - oy, x1 - BUF - ox, y1 - BUF - oy)
fig, axs = plt.subplots(1, 2, figsize=(14, 7.5))
for ax, (col, ttl, cmap) in zip(axs, [("NOx_g_per_km", "NOx", "YlOrRd"), ("PMx_g_per_km", "PM (scarico+usura)", "PuBu")]):
    gm.plot(ax=ax, color="#ececec", linewidth=0.5)
    gm[~gm.in_core].plot(ax=ax, color="#bdbdbd", linewidth=0.8)             # fascia di bordo: grigia, esclusa
    s = gm[gm.in_core & (gm[col] > 0)].sort_values(col); vmax = s[col].quantile(0.98)
    lw = 0.6 + 3.2 * (s[col] / vmax).clip(upper=1)
    s.plot(ax=ax, column=col, cmap=cmap, linewidth=lw, vmax=vmax, legend=True,
           legend_kwds={"label": f"{ttl}  [g per km di strada, totale simulazione]", "shrink": 0.7})
    xs, ys = core_utm.exterior.xy; ax.plot(xs, ys, "--", color="#555", lw=0.8)
    ax.set_title(f"{ttl}: solo nucleo a >{BUF:.0f} m dal bordo (grigio = esclusa)", fontsize=11); ax.set_aspect("equal"); ax.axis("off")
fig.suptitle(TITLE, fontsize=10); plt.tight_layout(); plt.savefig(OUT + "mappa_emissioni.png", dpi=150)

c = g[g.in_core]
print(f"archi con emissioni: {len(g)}; nel nucleo: {len(c)} ({c.length_m.sum()/1000:.1f} km di {g.length_m.sum()/1000:.1f} km)")
print("totali nel nucleo [g]:", c[["NOx_g", "PMx_g", "CO2_g"]].sum().round(0).to_dict(), "| su tutto il dominio:", g[["NOx_g", "PMx_g", "CO2_g"]].sum().round(0).to_dict())
print(c[c.length_m >= 30].sort_values("NOx_g_per_km", ascending=False)[["nome", "highway", "length_m", "NOx_g_per_km"]].head(5).round(1).to_string())
