#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Domanda oraria sintetica per 24 h e per categoria (auto, commerciali leggeri, pesanti) da edifici OSM, nel dominio annidato.
 - auto: produzione ~ superficie residenziale, attrazione ~ non residenziale; verso casa->lavoro al mattino, inverso alla sera
 - commerciali leggeri / pesanti: origini e destinazioni ~ attivita' commerciali e industriali
Con --ext 0 si generano solo viaggi interni (il traffico di scambio con l'esterno arriva dal dominio ampio via cutRoutes).
Profili orari, viaggi/giorno e quote di bordo sono ipotesi (vedi README): sostituirle con conteggi appena disponibili.
Uso: python scripts/domanda_oraria.py --objects inner_objects.osm --net inner.net.xml --out trips.xml [--seed 42] [--ext X] [--scale S]"""
import argparse, sys
from pathlib import Path
import numpy as np, sumolib
sys.path.insert(0, str(Path(__file__).parent))
from runlog import RunLog
from scenari import load_scenario
from osm_features import projector, load_ways, building_features

PROFILE = {
 "pc":  [0.7,.4,.3,.3,.5,1.2,3.5,7.5,8.5,6,5,5.2,6,6.2,5,5,6,8,8,5.5,3.5,2.5,1.7,1.2],
 "lcv": [.3,.3,.3,.3,.3,1,4,8,9,9,8,8,6,6,7,8,8,6,3,1.5,.8,.5,.4,.3],
 "hgv": [.8,.5,.5,.6,1.2,3,6,8.5,9,9,8.5,8,6,6.5,8,8,6.5,4,2.5,1.5,1.2,1,.9,.8]}
CAT = {"pc": dict(n=16000, ext=0.20, beta=1200), "lcv": dict(n=1200, ext=0.30, beta=2000), "hgv": dict(n=560, ext=0.60, beta=3000)}
def p_home_work(h): return 0.85 if 5 <= h < 10 else 0.5 if 10 <= h < 15 else 0.15 if 15 <= h < 20 else 0.5


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--objects", required=True); ap.add_argument("--net", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--ext", type=float, default=None, help="quota di viaggi con un estremo sul bordo (default: per categoria, 0.2/0.3/0.6)")
    ap.add_argument("--scale", type=float, default=1.0, help="moltiplicatore dei viaggi giornalieri")
    ap.add_argument("--scenario", default="", help="tipo di giorno definito in config/scenari.toml")
    ap.add_argument("--scenarios-file", default="config/scenari.toml")
    a = ap.parse_args()
    with RunLog("domanda_oraria", params=vars(a), inputs=[a.objects, a.net]) as log:
        rng = np.random.default_rng(a.seed)
        factors, profiles, commute = load_scenario(a.scenario, a.scenarios_file, PROFILE)
        net = sumolib.net.readNet(a.net); proj = projector(net)
        pts, P, A, H = building_features(load_ways(a.objects), proj)
        log.info("edifici usati: %d", len(pts))
        def reach(starts, nxt):
            seen, st = set(starts), list(starts)
            while st:
                for m in nxt(st.pop()):
                    if m not in seen: seen.add(m); st.append(m)
            return seen
        pas = [e for e in net.getEdges() if e.getFunction() == "" and e.allows("passenger")]
        out = lambda e: [m for m in e.getOutgoing() if m.allows("passenger") and m.getFunction() == ""]
        inc = lambda e: [m for m in e.getIncoming() if m.allows("passenger") and m.getFunction() == ""]
        best = set()
        for e in pas:
            if e in best: continue
            c = reach([e], out) & reach([e], inc)
            if len(c) > len(best): best = c
        fwd, bwd = reach(best, out), reach(best, inc)
        ids = [e.getID() for e in pas if e in best]; ix = {i: k for k, i in enumerate(ids)}
        def snap(x, y):
            cand = [(d, e) for e, d in net.getNeighboringEdges(x, y, 100) if e.getID() in ix]
            if not cand: return None
            slow = [c for c in cand if c[1].getSpeed() <= 14.0]
            return min(slow or cand, key=lambda c: c[0])[1].getID()
        Pe, Ae, He = (np.zeros(len(ids)) for _ in range(3)); lost = 0
        for (x, y), p, aa, h in zip(pts, P, A, H):
            e = snap(x, y)
            if e: Pe[ix[e]] += p; Ae[ix[e]] += aa; He[ix[e]] += h
            else: lost += 1
        if lost: log.warn("%d edifici senza strada carrabile entro 100 m (ignorati)", lost)
        eps = lambda v: v + 1e-3 * max(v.mean(), 1e-9); Pe, Ae, He = eps(Pe), eps(Ae), eps(He)
        xy = np.array([np.mean(net.getEdge(i).getShape(), axis=0) for i in ids])
        D = np.hypot(xy[:, None, 0] - xy[None, :, 0], xy[:, None, 1] - xy[None, :, 1])
        def kernel(w, beta):
            M = w[None, :] * np.exp(-D / beta); np.fill_diagonal(M, 0); return M / M.sum(1, keepdims=True)
        K = {("A", 1200): kernel(Ae, 1200), ("P", 1200): kernel(Pe, 1200), ("A", 2000): kernel(Ae, 2000), ("H", 3000): kernel(He, 3000)}
        (xmin, ymin), (xmax, ymax) = net.getBBoxXY()
        near = lambda pos, m=80: min(pos[0] - xmin, xmax - pos[0], pos[1] - ymin, ymax - pos[1]) < m
        ent = [e for e in pas if e in bwd and near(e.getFromNode().getCoord())]; ext = [e for e in pas if e in fwd and near(e.getToNode().getCoord())]
        we = np.array([e.getLaneNumber() * e.getSpeed() for e in ent]); wx = np.array([e.getLaneNumber() * e.getSpeed() for e in ext])
        log.info("archi %d (componente connessa); ingressi %d, uscite %d", len(ids), len(ent), len(ext))
        choice = lambda w: rng.choice(len(w), p=w / w.sum())
        trips = []
        for cat, c in CAT.items():
            e_share = c["ext"] if a.ext is None else a.ext
            hourly = rng.multinomial(int(c["n"] * a.scale * factors[cat]), np.array(profiles[cat]) / sum(profiles[cat]))
            for h, nh in enumerate(hourly):
                for _ in range(nh):
                    t = h * 3600 + rng.uniform(0, 3600); ext_trip = rng.random() < e_share
                    if cat == "pc":
                        hw = rng.random() < (p_home_work(h) if commute else 0.5); o_w, d_w, kk = (Pe, Ae, ("A", 1200)) if hw else (Ae, Pe, ("P", 1200))
                    elif cat == "lcv": o_w, d_w, kk = Ae, Ae, ("A", 2000)
                    else: o_w, d_w, kk = He, He, ("H", 3000)
                    if not ext_trip: o = choice(o_w); d = rng.choice(len(ids), p=K[kk][o]); trips.append((t, cat, ids[o], ids[d]))
                    elif rng.random() < .5 and ent: trips.append((t, cat, ent[choice(we)].getID(), ids[choice(d_w)]))
                    elif ext: trips.append((t, cat, ids[choice(o_w)], ext[choice(wx)].getID()))
        trips.sort(); Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        with open(a.out, "w") as f:
            f.write("<routes>\n")
            for k, (t, cat, o, d) in enumerate(trips): f.write(f'  <trip id="{cat}_{k}" type="{cat}" depart="{t:.2f}" from="{o}" to="{d}"/>\n')
            f.write("</routes>\n")
        log.info("viaggi: %s", {c: sum(1 for t in trips if t[1] == c) for c in CAT}); log.output(a.out)


if __name__ == "__main__":
    main()
