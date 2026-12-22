#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Mappe dei domini e delle reti SUMO; uso: --work WORK --out DIR."""
import argparse, tomllib
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from plot_common import network, lines, rect, save

def main():
    p=argparse.ArgumentParser(); p.add_argument('--work',required=True); p.add_argument('--out',required=True); a=p.parse_args()
    w=Path(a.work); cfg=w/'config_usata/domains.toml'
    if not cfg.exists(): cfg=Path('config/domains.toml')
    with cfg.open('rb') as f: d=tomllib.load(f)
    full=network(w/'nets/full.net.xml'); outer=network(w/'nets/outer.net.xml'); inner=network(w/'nets/inner.net.xml')
    fig,ax=plt.subplots(figsize=(10,8)); lines(full,ax,lw=.4)
    rect(ax,full,d['outer']['bbox'],'#2563EB'); rect(ax,full,d['inner']['bbox'],'#D97706')
    ax.legend(handles=[Patch(facecolor='none',edgecolor='#2563EB',label='Dominio ampio'),Patch(facecolor='none',edgecolor='#D97706',label='Dominio annidato')],loc='upper right')
    fig.text(.99,.01,'Dati: (c) OpenStreetMap contributors, ODbL',ha='right',fontsize=8);ax.set_title('SUMO-AQ | domini di calcolo'); save(fig,a.out,'01_domini')
    fig,axs=plt.subplots(1,2,figsize=(15,7))
    for ax,net,title in zip(axs,(outer,inner),('Rete ampia: arterie e raccordi','Rete annidata: dettaglio')):
        lines(net,ax,types=True,lw=.65); ax.set_title(title)
    fig.suptitle('Reti SUMO per categoria OSM (grigio: strade locali)')
    fig.text(.99,.01,'Dati: (c) OpenStreetMap contributors, ODbL',ha='right',fontsize=8)
    save(fig,a.out,'02_reti')
    from collections import defaultdict
    counts=defaultdict(float)
    for label,net in [('Ampia',outer),('Annidata',inner)]:
        for e in net.getEdges():
            if not e.getFunction(): counts[(label,e.getType().replace('highway.',''))]+=e.getLength()/1000
    import csv
    with (Path(a.out)/'02_lunghezze_km.csv').open('w',newline='') as f:
        wr=csv.writer(f);wr.writerow(['rete','tipo','km']);wr.writerows((k[0],k[1],round(v,3)) for k,v in sorted(counts.items()))
if __name__=='__main__': main()
