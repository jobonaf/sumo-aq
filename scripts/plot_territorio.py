#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Landuse semplificato e superfici per classe, senza rappresentare ogni edificio."""
import argparse, csv
from pathlib import Path
from collections import defaultdict
import matplotlib.pyplot as plt
from matplotlib.collections import PatchCollection
from matplotlib.patches import Polygon as MplPolygon
import sumolib
from osm_features import load_ways, landuse_polygons, projector
from plot_common import COLORS, save

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--work',required=True);ap.add_argument('--osm',required=True);ap.add_argument('--out',required=True);a=ap.parse_args()
    net=sumolib.net.readNet(str(Path(a.work)/'nets/outer.net.xml'))
    poly=landuse_polygons(load_ways(Path(a.osm)/'outer_landuse.osm'),projector(net))
    fig,ax=plt.subplots(figsize=(11,8)); area=defaultdict(float); patches=defaultdict(list)
    for g,c in poly:
        if g.is_empty: continue
        area[c]+=g.area/1e6
        for piece in (list(g.geoms) if g.geom_type=='MultiPolygon' else [g]):
            if piece.geom_type=='Polygon': patches[c].append(MplPolygon(list(piece.exterior.coords),closed=True))
    for c,items in patches.items():
        ax.add_collection(PatchCollection(items,facecolor=COLORS.get(c,'#aaa'),edgecolor='none',alpha=.6,label=c,rasterized=True))
    ax.autoscale();ax.set_aspect('equal');ax.axis('off');ax.legend(loc='upper right');ax.set_title('Usi del suolo OSM nel dominio ampio (poligoni disponibili)')
    fig.text(.99,.01,'Dati: (c) OpenStreetMap contributors, ODbL',ha='right',fontsize=8)
    save(fig,a.out,'03_territorio')
    with (Path(a.out)/'03_superfici_km2.csv').open('w',newline='') as f:
        wr=csv.writer(f);wr.writerow(['classe','superficie_km2']);wr.writerows((c,round(v,4)) for c,v in sorted(area.items()))
    fig,ax=plt.subplots(figsize=(8,4));keys=sorted(area);ax.bar(keys,[area[k] for k in keys],color=[COLORS.get(k,'#aaa') for k in keys]);ax.set_ylabel('km² di poligoni OSM (sovrapposizioni possibili)');ax.set_title('Superfici per classe territoriale');save(fig,a.out,'03_superfici')
if __name__=='__main__':main()
