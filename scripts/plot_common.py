# SPDX-License-Identifier: Apache-2.0
"""Utility per figure descrittive SUMO-AQ (senza accesso alla rete)."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import sumolib

COLORS = {'res':'#4C78A8','mix':'#8E77B8','com':'#F2A93B','ind':'#C0392B','pub':'#38A38A','none':'#AAAAAA'}
CATS = {'pc':'Auto','lcv':'Commerciali leggeri','hgv':'Pesanti'}

def save(fig, out, name):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / (name+'.png'), dpi=170, bbox_inches='tight')
    fig.savefig(out / (name+'.svg'), bbox_inches='tight')
    plt.close(fig)

def network(path):
    return sumolib.net.readNet(str(path), withInternal=False)

def lines(net, ax, color='#9CA3AF', lw=.4, types=False):
    from matplotlib.collections import LineCollection
    shapes, colors = [], []
    palette={'motorway':'#A63636','trunk':'#C75C37','primary':'#E89C3A','secondary':'#DFC45D','tertiary':'#65A0BC'}
    for e in net.getEdges():
        if e.getFunction(): continue
        shape=e.getShape()
        if len(shape)<2: continue
        shapes.append(shape)
        typ=e.getType().replace('highway.','').replace('_link','')
        colors.append(palette.get(typ, '#C5CBD2') if types else color)
    if shapes: ax.add_collection(LineCollection(shapes, colors=colors if types else color, linewidths=lw, rasterized=True))
    ax.autoscale(); ax.set_aspect('equal'); ax.axis('off')

def bbox_xy(net, bounds):
    w,s,e,n=bounds
    return [net.convertLonLat2XY(x,y) for x,y in ((w,s),(e,n))]

def rect(ax, net, bounds, color):
    from matplotlib.patches import Rectangle
    (x0,y0),(x1,y1)=bbox_xy(net,bounds)
    ax.add_patch(Rectangle((x0,y0),x1-x0,y1-y0,fill=False,edgecolor=color,lw=2.2))
