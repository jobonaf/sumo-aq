# SPDX-License-Identifier: Apache-2.0
"""Analisi oraria per categoria (auto / commerciali leggeri / pesanti) dagli edgeData di SUMO.
Uso: python analisi_oraria.py <net.xml> <cartella_run> <cartella_out> [buffer_m=300] [titolo]
Scrive: emissioni_orarie_per_arco.csv (formato lungo), emissioni_giornaliere_per_arco.gpkg/csv,
        profili_orari.png, mappe_ora_punta.png. Le statistiche e i colori usano solo gli archi a >buffer_m dal bordo."""
import sys, xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np, pandas as pd, geopandas as gpd, sumolib
sys.path.insert(0, str(Path(__file__).parent))
import conf
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from shapely.geometry import LineString, box
from pyproj import Transformer

NET, RUN, OUT = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]); OUT.mkdir(parents=True, exist_ok=True)
BUF = float(sys.argv[4]) if len(sys.argv) > 4 else float(conf.get("simulazione", "analisi.fascia_bordo_m"))
ZONE = conf.get("simulazione", "geo.fuso_utm"); EPSG = 32600 + ZONE
TITLE = sys.argv[5] if len(sys.argv) > 5 else ""
ATTR = sys.argv[7] if len(sys.argv) > 7 else ""                # es. "Dati stradali: (c) OpenStreetMap contributors, ODbL"
DOMAIN = sys.argv[6] if len(sys.argv) > 6 else None            # W,S,E,N in gradi: dominio nominale (se omesso: estensione della rete)
CATS = {"pc": "Auto", "lcv": "Commerciali leggeri", "hgv": "Pesanti"}
COL = {"pc": "#4c78a8", "lcv": "#f2a93b", "hgv": "#c0392b"}

net = sumolib.net.readNet(NET); ox, oy = net.getLocationOffset(); (x0, y0), (x1, y1) = net.getBBoxXY()
if DOMAIN:
    _t = Transformer.from_crs("EPSG:4326", f"EPSG:{EPSG}", always_xy=True)
    _w, _s, _e, _n = map(float, DOMAIN.split(","))
    (x0, y0), (x1, y1) = [(p[0] + ox, p[1] + oy) for p in (_t.transform(_w, _s), _t.transform(_e, _n))]
core_net = box(x0 + BUF, y0 + BUF, x1 - BUF, y1 - BUF)
tr = Transformer.from_crs(f"EPSG:{EPSG}", "EPSG:4326", always_xy=True)
info = {}
for e in net.getEdges():
    if e.getFunction() != "": continue
    sh = LineString(e.getShape())
    info[e.getID()] = dict(length=e.getLength(), core=core_net.contains(sh.interpolate(.5, normalized=True)),
                           nome=e.getName(), highway=e.getType().split(".")[-1], shape=e.getShape(), way=(e.getParam("origId") or "").split("#")[0].lstrip("-"))

rows = []
for c in CATS:
    em = {}
    for iv in ET.parse(RUN / f"edgedata_emis_{c}.xml").getroot().iter("interval"):
        h = int(float(iv.get("begin")) // 3600) % 24
        for e in iv.iter("edge"):
            k = (e.get("id"), h); a = em.setdefault(k, [0.0, 0.0, 0.0])
            a[0] += float(e.get("NOx_abs", 0)) / 1000; a[1] += float(e.get("PMx_abs", 0)) / 1000; a[2] += float(e.get("CO2_abs", 0)) / 1000
    tf = {}
    for iv in ET.parse(RUN / f"edgedata_traf_{c}.xml").getroot().iter("interval"):
        h = int(float(iv.get("begin")) // 3600) % 24
        for e in iv.iter("edge"):
            k = (e.get("id"), h); a = tf.setdefault(k, [0.0, 0.0])
            a[0] += float(e.get("entered", 0)); a[1] += float(e.get("sampledSeconds", 0))
    for k in sorted(set(em) | set(tf)):
        if k[0] not in info: continue
        n, s = tf.get(k, [0, 0]); v = em.get(k, [0, 0, 0])
        rows.append(dict(edge=k[0], hour=k[1], cat=c, NOx_g=v[0], PMx_g=v[1], CO2_g=v[2], entered=n, veh_s=s,
                         vkm=n * info[k[0]]["length"] / 1000, in_core=info[k[0]]["core"]))
df = pd.DataFrame(rows); df.to_csv(OUT / "emissioni_orarie_per_arco.csv", index=False)
core = df[df.in_core]
H = np.arange(24)
piv = lambda col, d=core: d.pivot_table(index="hour", columns="cat", values=col, aggfunc="sum").reindex(H).fillna(0)[list(CATS)]
nox, pm, vkm, vs = piv("NOx_g"), piv("PMx_g"), piv("vkm"), piv("veh_s")
ef = (nox / vkm.where(vkm > 5)).astype(float)                      # g NOx per veicolo-km, solo ore con traffico sufficiente
spd = (vkm * 1000 / vs.where(vs > 0)) * 3.6                        # km/h medi (veicolo-km / veicolo-ore)
tot = nox.sum(axis=1); peak = int(tot.idxmax())

fig, ax = plt.subplots(2, 2, figsize=(13, 8.5), sharex=True)
for a, (d, ttl, yl) in zip(ax.flat[:2], [(vkm, "Veicoli-km per ora", "veicoli-km/h"), (nox, "NOx emesso per ora", "g/h")]):
    bot = np.zeros(24)
    for c in CATS: a.bar(H, d[c], bottom=bot, color=COL[c], label=CATS[c], width=.85); bot += d[c].values
    a.set_title(ttl); a.set_ylabel(yl)
for c in CATS: ax[1, 0].plot(H, ef[c], "-o", ms=3, color=COL[c], label=CATS[c]); ax[1, 1].plot(H, spd[c], "-o", ms=3, color=COL[c], label=CATS[c])
ax[1, 0].set_title("Fattore di emissione NOx"); ax[1, 0].set_ylabel("g per veicolo-km"); ax[1, 0].set_yscale("log")
ax[1, 1].set_title("Velocita' media (veicolo-km / veicolo-ore)"); ax[1, 1].set_ylabel("km/h")
for a in ax[1]: a.set_xlabel("ora del giorno"); a.set_xticks(range(0, 24, 3))
ax[0, 0].legend(frameon=False, fontsize=9)
fig.suptitle((TITLE + " - " if TITLE else "") + f"solo nucleo a >{BUF:.0f} m dal bordo", fontsize=10); plt.tight_layout()
if ATTR: fig.text(0.995, 0.004, ATTR, ha="right", va="bottom", fontsize=7, color="#555")
plt.savefig(OUT / "profili_orari.png", dpi=140)

# --- mappe: NOx nell'ora di punta e quota di NOx dei veicoli non-auto sull'intera giornata
tr_xy = lambda sh: LineString(zip(*tr.transform(*zip(*[(x - ox, y - oy) for x, y in sh]))))
d_day = df.pivot_table(index="edge", columns="cat", values="NOx_g", aggfunc="sum").reindex(columns=list(CATS)).fillna(0)
d_pk = df[df.hour == peak].groupby("edge")[["NOx_g", "PMx_g", "CO2_g"]].sum()
g = pd.DataFrame({"length_m": {e: v["length"] for e, v in info.items()}, "nome": {e: v["nome"] for e, v in info.items()},
                  "highway": {e: v["highway"] for e, v in info.items()}, "osm_way": {e: v["way"] for e, v in info.items()},
                  "in_core": {e: v["core"] for e, v in info.items()}}).loc[d_day.index]
for c in CATS: g[f"NOx_g_{c}_giorno"] = d_day[c]
g["NOx_g_giorno"] = d_day.sum(axis=1); g["quota_NOx_non_auto"] = 100 * (d_day["lcv"] + d_day["hgv"]) / g["NOx_g_giorno"].where(g["NOx_g_giorno"] > 0)
g[f"NOx_g_ora{peak}"] = d_pk["NOx_g"].reindex(g.index).fillna(0)
g[f"NOx_g_per_km_ora{peak}"] = g[f"NOx_g_ora{peak}"] / (g.length_m / 1000)
g[f"PMx_g_ora{peak}"] = d_pk["PMx_g"].reindex(g.index).fillna(0)
g[f"PMx_g_per_km_ora{peak}"] = g[f"PMx_g_ora{peak}"] / (g.length_m / 1000)
gg = gpd.GeoDataFrame(g.reset_index(names="edge"), geometry=[tr_xy(info[e]["shape"]) for e in g.index], crs="EPSG:4326")
gg.drop(columns="geometry").to_csv(OUT / "emissioni_giornaliere_per_arco.csv", index=False)
gg.to_file(OUT / "emissioni_giornaliere_per_arco.gpkg", layer="archi", driver="GPKG")
gm = gg.to_crs(EPSG); core_utm = box(x0 + BUF - ox, y0 + BUF - oy, x1 - BUF - ox, y1 - BUF - oy)
fig, axs = plt.subplots(1, 3, figsize=(20, 6.4))
for a, (col, lab, cmap) in zip(axs, [(f"NOx_g_per_km_ora{peak}", f"NOx ora {peak}-{peak+1} [g/km di strada]", "YlOrRd"),
                                     (f"PMx_g_per_km_ora{peak}", f"PM ora {peak}-{peak+1} [g/km di strada]", "PuBu"),
                                     ("quota_NOx_non_auto", "quota di NOx da commerciali leggeri e pesanti [%], giornata", "Purples")]):
    gm.plot(ax=a, color="#ececec", linewidth=.5); gm[~gm.in_core].plot(ax=a, color="#bdbdbd", linewidth=.8)
    s = gm[gm.in_core & (gm[col] > 0) & (gm.length_m >= 30)].sort_values(col); vmax = s[col].quantile(.98)
    s.plot(ax=a, column=col, cmap=cmap, vmax=vmax, linewidth=.6 + 3.2 * (s[col] / vmax).clip(upper=1), legend=True, legend_kwds={"label": lab, "shrink": .7})
    xs, ys = core_utm.exterior.xy; a.plot(xs, ys, "--", color="#555", lw=.8); a.set_aspect("equal"); a.axis("off")
fig.suptitle((TITLE + " - " if TITLE else "") + f"nucleo a >{BUF:.0f} m dal bordo (grigio = escluso)", fontsize=10); plt.tight_layout()
if ATTR: fig.text(0.995, 0.004, ATTR, ha="right", va="bottom", fontsize=7, color="#555")
plt.savefig(OUT / "mappe_ora_punta.png", dpi=140)

pr = lambda s: s.round(1).to_dict()
print(f"ora di punta NOx (nucleo): {peak}-{peak+1}; NOx giornaliero nucleo [kg]:", {c: round(nox[c].sum() / 1000, 2) for c in CATS})
print("quota NOx per categoria [%]:", {c: round(100 * nox[c].sum() / nox.values.sum(), 1) for c in CATS}, "| quota veicoli-km [%]:", {c: round(100 * vkm[c].sum() / vkm.values.sum(), 1) for c in CATS})
print("g NOx/veic-km giornaliero:", {c: round(nox[c].sum() / vkm[c].sum(), 3) for c in CATS}, "| PM g/veic-km:", {c: round(pm[c].sum() / vkm[c].sum(), 4) for c in CATS})
print("veicoli-km nucleo [km/giorno]:", {c: round(vkm[c].sum()) for c in CATS})
