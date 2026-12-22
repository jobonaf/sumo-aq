#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Profili di partenze richieste, arrivi completati e traffico simulato."""
import argparse
import csv
import xml.etree.ElementTree as ET
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

CATS = {'pc': 'Auto', 'lcv': 'Commerciali leggeri', 'hgv': 'Pesanti'}
COL = {'pc': '#4c78a8', 'lcv': '#f2a93b', 'hgv': '#c0392b'}


def category(ident, typ):
    for c in CATS:
        if typ in (c, 'fleet_' + c) or ident.startswith((c + '_', 'ext_' + c + '_')):
            return c
    return None


def departures(path):
    values = np.zeros((24, 3))
    if not path.exists():
        return values
    for _, el in ET.iterparse(path, events=('end',)):
        if el.tag == 'trip':
            c = category(el.get('id', ''), el.get('type', ''))
            if c:
                h = int(float(el.get('depart', '0')) // 3600)
                if 0 <= h < 24:
                    values[h, list(CATS).index(c)] += 1
        el.clear()
    return values


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--work', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    w = Path(a.work)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    local = departures(w / 'run/nested/trips_local.xml')
    outer = departures(w / 'run/outer.trips.xml')
    arrivals = np.zeros((24, 3))
    flows = np.zeros((24, 3))
    tripinfo = w / 'run/nested/tripinfo.xml'
    has_arrivals = tripinfo.exists()
    if has_arrivals:
        for _, el in ET.iterparse(tripinfo, events=('end',)):
            if el.tag == 'tripinfo':
                c = category(el.get('id', ''), el.get('vType', ''))
                if c:
                    h = int(float(el.get('arrival', '-1')) // 3600)
                    if 0 <= h < 24:
                        arrivals[h, list(CATS).index(c)] += 1
            el.clear()
    csvfile = w / 'out/nested/emissioni_orarie_per_arco.csv'
    has_flows = csvfile.exists()
    if has_flows:
        with csvfile.open(newline='') as f:
            for row in csv.DictReader(f):
                c = row.get('cat')
                h = int(row['hour'])
                if c in CATS and 0 <= h < 24 and row.get('in_core', '').lower() in ('true', '1'):
                    flows[h, list(CATS).index(c)] += float(row['vkm'])
    panels = [
        ('Partenze richieste nella zona di dettaglio', local, 'Viaggi/h'),
        ('Partenze richieste nel dominio ampio', outer, 'Viaggi/h'),
    ]
    if has_arrivals:
        panels.append(('Arrivi completati nella zona di dettaglio', arrivals, 'Viaggi/h'))
    panels.append(('Traffico simulato nella zona di dettaglio, esclusa la fascia di bordo', flows, 'Veicoli-km/h'))
    fig, axs = plt.subplots(len(panels), 1, figsize=(11.5, 3.0 * len(panels) + 1.2), sharex=True)
    for ax, (title, values, ylabel) in zip(axs, panels):
        for j, c in enumerate(CATS):
            ax.plot(range(24), values[:, j], lw=1.8, color=COL[c], label=CATS[c])
        ax.set_title(title, fontsize=11, pad=9)
        ax.set_ylabel(ylabel)
        ax.grid(alpha=.2)
    handles, labels = axs[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='center right', bbox_to_anchor=(.98, .78), ncol=1, frameon=False)
    axs[-1].set_xticks(range(0, 24, 2))
    axs[-1].set_xlabel('Ora del giorno')
    fig.subplots_adjust(left=.09, right=.77, top=.94, bottom=.07, hspace=.52)
    fig.savefig(out / '06_profili.png', dpi=170, bbox_inches='tight')
    fig.savefig(out / '06_profili.svg', bbox_inches='tight')
    plt.close(fig)
    with (out / '06_profili.csv').open('w', newline='') as f:
        wr = csv.writer(f)
        wr.writerow(['ora', 'categoria', 'partenze_locali_richieste', 'partenze_ampie_richieste',
                     'arrivi_completati_dettaglio', 'veicoli_km_parte_centrale'])
        for h in range(24):
            for j, c in enumerate(CATS):
                wr.writerow([h, c, int(local[h, j]), int(outer[h, j]),
                             int(arrivals[h, j]) if has_arrivals else '',
                             round(flows[h, j], 3) if has_flows else ''])


if __name__ == '__main__':
    main()
