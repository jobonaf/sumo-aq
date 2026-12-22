#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Mappe domini e reti SUMO; uso: --work WORK --out DIR."""
import argparse, csv, tomllib
from collections import defaultdict
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from plot_common import network, lines, rect, save

PALETTE = [('motorway','#A63636'),('trunk','#C75C37'),('primary','#E89C3A'),('secondary','#DFC45D'),('tertiary','#65A0BC'),('locali','#C5CBD2')]

def main():
    p=argparse.ArgumentParser();p.add_argument('--work',required=True);p.add_argument('--out',required=True);a=p.parse_args()
    w=Path(a.work);cfg=w/'config_usata/domains.toml'
    if not cfg.exists():cfg=Path('config/domains.toml')
    with cfg.open('rb') as f:d=tomllib.load(f)
    full=network(w/'nets/full.net.xml');outer=network(w/'nets/outer.net.xml');inner=network(w/'nets/inner.net.xml')
    fig,ax=plt.subplots(figsize=(13,8));fig.subplots_adjust(left=.03,right=.83,top=.92,bottom=.06)
    lines(full,ax,lw=.45);rect(ax,full,d['outer']['bbox'],'#2563EB');rect(ax,full,d['inner']['bbox'],'#D97706')
    fig.legend(handles=[Line2D([0],[0],color='#2563EB',lw=2.5,label='Dominio ampio'),Line2D([0],[0],color='#D97706',lw=2.5,label='Dominio di dettaglio')],loc='center right',bbox_to_anchor=(.995,.56),frameon=False)
    ax.set_title('Domini di calcolo',fontsize=14)
    fig.text(.99,.015,'Dati: © OpenStreetMap contributors, ODbL',ha='right',fontsize=8)
    save(fig,a.out,'01_domini')
    fig,axs=plt.subplots(1,2,figsize=(15,7.5));fig.subplots_adjust(left=.03,right=.98,top=.88,bottom=.16,wspace=.07)
    for ax,net,title in zip(axs,(outer,inner),('Dominio ampio: arterie e raccordi','Dominio di dettaglio: tutte le strade')):
        lines(net,ax,types=True,lw=.7);ax.set_title(title,fontsize=12,pad=12)
    handles=[Line2D([0],[0],color=color,lw=3,label=label) for label,color in PALETTE]
    fig.legend(handles=handles,loc='lower center',bbox_to_anchor=(.5,.065),ncol=6,frameon=False)
    fig.text(.99,.015,'Dati: © OpenStreetMap contributors, ODbL',ha='right',fontsize=8)
    save(fig,a.out,'02_reti')
    counts=defaultdict(float)
    for label,net in [('Ampia',outer),('Dettaglio',inner)]:
        for e in net.getEdges():
            if not e.getFunction():counts[(label,e.getType().replace('highway.',''))]+=e.getLength()/1000
    with (Path(a.out)/'02_lunghezze_km.csv').open('w',newline='') as f:
        wr=csv.writer(f);wr.writerow(['rete','tipo','km']);wr.writerows((k[0],k[1],round(v,3)) for k,v in sorted(counts.items()))
if __name__=='__main__':main()
