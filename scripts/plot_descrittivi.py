#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Orchestratore: python scripts/plot_descrittivi.py --work work/mia_corsa --osm data/osm"""
import argparse,subprocess,sys
from pathlib import Path

def main():
    p=argparse.ArgumentParser();p.add_argument('--work',required=True);p.add_argument('--osm',default='data/osm');p.add_argument('--out');a=p.parse_args()
    out=Path(a.out or str(Path(a.work)/'out/descrizione'));out.mkdir(parents=True,exist_ok=True)
    for script in ('plot_domini_reti.py','plot_territorio.py','plot_domanda.py','plot_profili.py','plot_flotta.py'):
        cmd=[sys.executable,str(Path(__file__).parent/script),'--work',a.work,'--out',str(out)]
        if script=='plot_territorio.py':cmd+=['--osm',a.osm]
        print('+',' '.join(cmd),flush=True);subprocess.run(cmd,check=True)
if __name__=='__main__':main()
