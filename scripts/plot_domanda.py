#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Potenziali auto/merci e diagnostica agganci, separati per origine territoriale."""
import argparse, csv
from collections import defaultdict
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
from plot_common import COLORS, save

SHORT = {'landuse_esterno':'landuse','edifici_interni':'edifici','ampia_mista':'misto'}
LONG = {'landuse_esterno':'Usi del suolo esterni','edifici_interni':'Edifici interni','ampia_mista':'Usi del suolo ed edifici interni'}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--work',required=True);ap.add_argument('--out',required=True);a=ap.parse_args()
    diag=Path(a.work)/'diagnostica'; data=defaultdict(lambda:np.zeros(3)); bins=defaultdict(int);stats=defaultdict(lambda:[0,0])
    for filename in ('ampia_territorio.csv','dettaglio_territorio.csv'):
        path=diag/filename
        if not path.exists():continue
        scope=filename.split('_')[0]
        with path.open(newline='') as f:
            for row in csv.DictReader(f):
                origin=row.get('origine') or ('ampia_mista' if scope=='ampia' else 'edifici_interni')
                key=(scope,origin,row['classe']);data[key]+=np.array([float(row[x]) for x in ('P','A','H')])
                stats[(scope,origin)][0]+=int(row['elementi']);stats[(scope,origin)][1]+=int(row['non_agganciati'])
        hist=path.with_name(path.stem+'_distanze.csv')
        if hist.exists():
            with hist.open(newline='') as f:
                for row in csv.DictReader(f):
                    origin=row.get('origine') or ('ampia_mista' if scope=='ampia' else 'edifici_interni')
                    if row['classe_distanza_m']!='non_agganciato':
                        bins[(scope,origin,int(row['classe_distanza_m']))]+=int(row['elementi'])
    if not data:raise SystemExit(f'Mancano CSV diagnostici in {diag}')
    keys=sorted(data);labels=[f'{scope} · {SHORT.get(origin,origin)} · {cl}' for scope,origin,cl in keys]
    def chart(columns,titles,filename,heading):
        fig,axs=plt.subplots(1,len(columns),figsize=(14,max(5,len(keys)*.48)),squeeze=False)
        for ax,j,title in zip(axs[0],columns,titles):
            ax.barh(labels,[data[k][j] for k in keys],color=[COLORS.get(k[2],'#aaa') for k in keys])
            ax.set_title(title,pad=10);ax.set_xlabel('m² utili ponderati',labelpad=8);ax.invert_yaxis()
            if ax is not axs[0][0]:ax.tick_params(axis='y',labelleft=False)
        fig.subplots_adjust(left=.23,right=.97,top=.82,bottom=.17,wspace=.12)
        fig.suptitle(heading,y=.97,fontsize=12)
        save(fig,a.out,filename)
    chart([0,1],['Produzione auto (P)','Attrazione auto (A)'],'04_domanda_auto','Domanda auto: potenziali di origine e destinazione')
    chart([2,2],['Produzione merci (H)','Attrazione merci (H)'],'04_domanda_merci','Merci: potenziali di origine e destinazione')
    groups=sorted(stats);fig,axs=plt.subplots(len(groups),1,figsize=(10,max(4,3.2*len(groups))),squeeze=False)
    for ax,(scope,origin) in zip(axs[:,0],groups):
        xx=sorted(d for s,o,d in bins if (s,o)==(scope,origin));yy=[bins[(scope,origin,d)] for d in xx]
        if xx:ax.bar(xx,yy,width=9,align='edge',color='#4C78A8')
        n,lost=stats[(scope,origin)];label=LONG.get(origin,origin)
        ax.set_title(f'{scope}: {label} | {n-lost} agganciati, {lost} non agganciati')
        ax.set_ylabel('Elementi');ax.set_xlabel('Distanza dalla strada [m], classi di 10 m');ax.grid(axis='y',alpha=.2)
        if scope=='dettaglio':threshold,caption=100,'Distanza massima di aggancio: 100 m'
        elif origin=='landuse_esterno':threshold,caption=800,'Raggio di ricerca iniziale: 800 m'
        elif origin=='edifici_interni':threshold,caption=150,'Raggio di ricerca iniziale: 150 m'
        else:threshold,caption=None,None
        if threshold is not None:
            ax.axvline(threshold,color='#C0392B',ls='--',lw=1,label=caption)
            ax.legend(loc='upper right',fontsize=9,frameon=False)
    fig.tight_layout();save(fig,a.out,'05_agganci')
if __name__=='__main__':main()
