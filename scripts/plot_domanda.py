#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Barplot potenziali territoriali e istogramma distanze aggancio da CSV diagnostici."""
import argparse,csv
from pathlib import Path
from collections import defaultdict
import matplotlib.pyplot as plt
import numpy as np
from plot_common import COLORS,save

def main():
    p=argparse.ArgumentParser();p.add_argument('--work',required=True);p.add_argument('--out',required=True);a=p.parse_args()
    diag=Path(a.work)/'diagnostica'; data=defaultdict(lambda:np.zeros(3)); bins=defaultdict(int); lost=0; total=0
    for fn in ('ampia_territorio.csv','dettaglio_territorio.csv'):
        path=diag/fn
        if not path.exists():continue
        with path.open(newline='') as f:
            for row in csv.DictReader(f):
                scope=fn.split('_')[0]; key=(scope,row['classe'])
                data[key]+=np.array([float(row[x]) for x in ('P','A','H')]);total+=int(row['elementi']);lost+=int(row['non_agganciati'])
        hp=path.with_name(path.stem+'_distanze.csv')
        if hp.exists():
            with hp.open(newline='') as f:
                for row in csv.DictReader(f):
                    if row['classe_distanza_m']!='non_agganciato':bins[int(row['classe_distanza_m'])]+=int(row['elementi'])
    if not total:raise SystemExit('Mancano CSV diagnostici in '+str(diag))
    keys=sorted(data);labels=[f'{scope}: {cl}' for scope,cl in keys]
    fig,axs=plt.subplots(1,3,figsize=(16,max(4,len(keys)*.42)))
    for j,(ax,title) in enumerate(zip(axs,['Produzione auto P','Attrazione auto A','Attrazione merci H'])):
        ax.barh(labels,[data[k][j] for k in keys],color=[COLORS.get(k[1],'#aaa') for k in keys]);ax.set_title(title);ax.set_xlabel('m² utili ponderati (non viaggi)');ax.invert_yaxis()
    fig.suptitle('Potenziali territoriali prima del modello gravitazionale', y=.99)
    fig.subplots_adjust(top=.83,wspace=.7,left=.12,right=.98);save(fig,a.out,'04_domanda')
    fig,ax=plt.subplots(figsize=(8,4))
    if bins:ax.bar(sorted(bins),[bins[k] for k in sorted(bins)],width=9,align='edge',color='#4C78A8')
    ax.set_title(f'Agganci: {total-lost} riusciti, {lost} mancanti su {total} elementi');ax.set_xlabel('Distanza dalla strada [m]');ax.set_ylabel('Elementi')
    save(fig,a.out,'05_agganci')
if __name__=='__main__':main()
