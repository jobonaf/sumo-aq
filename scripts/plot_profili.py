#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Partenze richieste, arrivi completati (solo tripinfo), flusso veicoli-km orario."""
import argparse,csv,xml.etree.ElementTree as ET
from pathlib import Path
from collections import defaultdict
import numpy as np
import matplotlib.pyplot as plt
from plot_common import CATS,save

def category(ident,typ):
    for c in CATS:
        if typ in (c,'fleet_'+c) or ident.startswith((c+'_','ext_'+c+'_')):return c
    return None

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--work',required=True);ap.add_argument('--out',required=True);a=ap.parse_args()
    w=Path(a.work); starts=np.zeros((24,3));arrivals=np.zeros((24,3));flows=np.zeros((24,3));has_arrivals=False
    # Partenze richieste, NON partenze effettive. Sommare le sorgenti della corsa nested.
    files=[w/'run/nested/trips_local.xml',w/'run/outer.trips.xml']
    for file in files:
        if not file.exists():continue
        for _,el in ET.iterparse(file,events=('end',)):
            if el.tag=='trip':
                c=category(el.get('id',''),el.get('type',''))
                if c:
                    h=int(float(el.get('depart','0'))//3600)
                    if 0<=h<24:starts[h,list(CATS).index(c)]+=1
            el.clear()
    tripinfo=w/'run/nested/tripinfo.xml'
    if tripinfo.exists():
        has_arrivals=True
        for _,el in ET.iterparse(tripinfo,events=('end',)):
            if el.tag=='tripinfo':
                c=category(el.get('id',''),el.get('vType',''))
                if c:
                    h=int(float(el.get('arrival','-1'))//3600)
                    if 0<=h<24:arrivals[h,list(CATS).index(c)]+=1
            el.clear()
    csvfile=w/'out/nested/emissioni_orarie_per_arco.csv'
    if csvfile.exists():
        with csvfile.open(newline='') as f:
            for row in csv.DictReader(f):
                c=row.get('cat');h=int(row['hour'])
                if c in CATS and 0<=h<24 and row.get('in_core','').lower() in ('true','1'):
                    flows[h,list(CATS).index(c)]+=float(row['vkm'])
    fig,axs=plt.subplots(3,1,figsize=(11,9),sharex=True)
    for ax,values,title in zip(axs,(starts,arrivals,flows),('Partenze richieste (due sorgenti; possibili viaggi esterni non ritagliati)','Arrivi completati nella rete annidata' if has_arrivals else 'Arrivi non disponibili: abilitare DIAGNOSTICA=1','Flusso nel nucleo: veicoli-km/h')):
        if ax is not axs[1] or has_arrivals:
            for j,c in enumerate(CATS):ax.plot(range(24),values[:,j],label=CATS[c],lw=1.8)
        ax.set_title(title);ax.grid(alpha=.2)
    axs[0].legend(ncol=3);axs[-1].set_xticks(range(0,24,2));axs[-1].set_xlabel('Ora');fig.tight_layout();save(fig,a.out,'06_profili')
    with (Path(a.out)/'06_profili.csv').open('w',newline='') as f:
        wr=csv.writer(f);wr.writerow(['ora','categoria','partenze_richieste','arrivi_completati','veicoli_km_nucleo'])
        for h in range(24):
            for j,c in enumerate(CATS):wr.writerow([h,c,int(starts[h,j]),int(arrivals[h,j]) if has_arrivals else '',round(flows[h,j],3)])
if __name__=='__main__':main()
