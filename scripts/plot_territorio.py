#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Landuse OSM nel dominio ampio, ritagliato alla bbox e con legenda esplicita."""
import argparse,csv,tomllib
from pathlib import Path
from collections import defaultdict
import matplotlib.pyplot as plt
from matplotlib.collections import PatchCollection
from matplotlib.patches import Polygon as MplPolygon,Patch
from shapely.geometry import box
import sumolib
from osm_features import load_ways,landuse_polygons,projector
from plot_common import COLORS,save

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--work',required=True);ap.add_argument('--osm',required=True);ap.add_argument('--out',required=True);a=ap.parse_args()
    w=Path(a.work);net=sumolib.net.readNet(str(w/'nets/outer.net.xml'))
    cfg=w/'config_usata/domains.toml'
    if not cfg.exists():cfg=Path('config/domains.toml')
    with cfg.open('rb') as f:bounds=tomllib.load(f)['outer']['bbox']
    proj=projector(net);west,south,east,north=bounds
    x0,y0=proj(west,south);x1,y1=proj(east,north);clip=box(x0,y0,x1,y1)
    poly=landuse_polygons(load_ways(Path(a.osm)/'outer_landuse.osm'),proj)
    fig,ax=plt.subplots(figsize=(12,8));area=defaultdict(float);patches=defaultdict(list)
    for g,c in poly:
        g=g.intersection(clip)
        if g.is_empty:continue
        area[c]+=g.area/1e6
        for piece in (list(g.geoms) if hasattr(g,'geoms') else [g]):
            if piece.geom_type=='Polygon':patches[c].append(MplPolygon(list(piece.exterior.coords),closed=True))
    for c,items in sorted(patches.items()):
        ax.add_collection(PatchCollection(items,facecolor=COLORS.get(c,'#aaa'),edgecolor='none',alpha=.65,rasterized=True))
    ax.set_xlim(x0,x1);ax.set_ylim(y0,y1);ax.set_aspect('equal');ax.axis('off')
    handles=[Patch(facecolor=COLORS.get(c,'#aaa'),label={'res':'Residenziale','mix':'Misto','com':'Commerciale','ind':'Industriale','pub':'Servizi pubblici','none':'Altro'}.get(c,c)) for c in sorted(patches)]
    if handles:fig.legend(handles=handles,loc='center right',bbox_to_anchor=(.99,.55),frameon=False)
    fig.subplots_adjust(left=.03,right=.79,top=.9,bottom=.05)
    ax.set_title('Usi del suolo OSM nel dominio ampio',fontsize=13)
    fig.text(.99,.015,'Dati: © OpenStreetMap contributors, ODbL',ha='right',fontsize=8)
    save(fig,a.out,'03_territorio')
    with (Path(a.out)/'03_superfici_km2.csv').open('w',newline='') as f:
        wr=csv.writer(f);wr.writerow(['classe','superficie_km2']);wr.writerows((c,round(v,4)) for c,v in sorted(area.items()))
    fig,ax=plt.subplots(figsize=(8,4));keys=sorted(area)
    ax.bar(keys,[area[k] for k in keys],color=[COLORS.get(k,'#aaa') for k in keys]);ax.set_ylabel('km² di poligoni OSM (sovrapposizioni possibili)');ax.set_title('Superfici per classe territoriale')
    save(fig,a.out,'03_superfici')
if __name__=='__main__':main()
