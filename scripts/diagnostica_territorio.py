# SPDX-License-Identifier: Apache-2.0
"""Aggregati sempre; dettagli elemento-per-elemento solo con DIAGNOSTICA=1."""
import csv, os
from collections import defaultdict
from pathlib import Path

def write(path, pts, P, A, H, classes, records):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    sums=defaultdict(lambda:[0,0.,0.,0.,0,0]); hist=defaultdict(int)
    detailed=os.environ.get('DIAGNOSTICA')=='1'
    detail=[]
    for (x,y),p,a,h,c,(ok,d,edge) in zip(pts,P,A,H,classes,records):
        v=sums[c];v[0]+=1;v[1]+=float(p);v[2]+=float(a);v[3]+=float(h);v[4]+=int(ok);v[5]+=int(not ok)
        hist['non_agganciato' if not ok else str(int(d//10)*10)]+=1
        if detailed:detail.append([c,x,y,p,a,h,int(ok),round(d,3) if d is not None else '',edge or ''])
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f);w.writerow(['classe','elementi','P','A','H','agganciati','non_agganciati'])
        for c,v in sorted(sums.items()):w.writerow([c,*v])
    hp=path.with_name(path.stem+'_distanze.csv')
    with hp.open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f);w.writerow(['classe_distanza_m','elementi']);w.writerows(sorted(hist.items()))
    if detailed:
        dp=path.with_name(path.stem+'_dettaglio.csv')
        with dp.open('w',newline='',encoding='utf-8') as f:
            w=csv.writer(f);w.writerow(['classe','x_rete','y_rete','P','A','H','agganciato','distanza_m','arco']);w.writerows(detail)
