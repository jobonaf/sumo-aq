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
import conf
from runlog import RunLog
from scenari import load_scenario
from osm_features import projector, load_ways, building_features
from diagnostica_territorio import write as write_diagnostic

PROFILE, ANDATA = conf.profiles("base")
CAT = {c: dict(n=conf.get("domanda", f"dettaglio.{c}.viaggi"), ext=conf.get("domanda", f"dettaglio.{c}.quota_bordo"),
               beta=conf.get("domanda", f"dettaglio.{c}.distanza_m")) for c in conf.CATS}
SNAP = conf.get("domanda", "aggancio.dettaglio")

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--objects", required=True); ap.add_argument("--net", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--ext", type=float, default=None, help="quota di viaggi con un estremo sul bordo (default: per categoria, 0.2/0.3/0.6)")
    ap.add_argument("--scale", type=float, default=1.0, help="moltiplicatore dei viaggi giornalieri")
    ap.add_argument("--scenario", default="", help="tipo di giorno definito in config/scenari.toml")
    ap.add_argument("--scenarios-file", default=str(conf.DIR / "scenari.toml"))
    a = ap.parse_args()
    with RunLog("domanda_oraria", params=vars(a), inputs=[a.objects, a.net, conf.DIR / "domanda.toml", conf.DIR / "profili_orari.csv", conf.DIR / "territorio.toml"]) as log:
        rng = np.random.default_rng(a.seed)
        factors, profiles, commute = load_scenario(a.scenario, a.scenarios_file, PROFILE)
        net = sumolib.net.readNet(a.net); proj = projector(net)
        pts, P, A, H, classes = building_features(load_ways(a.objects), proj, with_classes=True)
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
            cand = [(d, e) for e, d in net.getNeighboringEdges(x, y, SNAP["raggio_edifici_m"]) if e.getID() in ix]
            if not cand: return None
            slow = [c for c in cand if c[1].getSpeed() <= SNAP["velocita_preferita_max_ms"]]
            return min(slow or cand, key=lambda c: c[0])
        Pe, Ae, He = (np.zeros(len(ids)) for _ in range(3)); lost = 0; diagnostics = []
        for (x, y), p, aa, h in zip(pts, P, A, H):
            e = snap(x, y)
            if e:
                dist, edge = e; eid = edge.getID()
                Pe[ix[eid]] += p; Ae[ix[eid]] += aa; He[ix[eid]] += h
                diagnostics.append((True, dist, eid))
            else:
                lost += 1; diagnostics.append((False, None, None))
        if a.out.endswith("trips_local.xml"):
            dest = Path(a.out).parents[2] / "diagnostica/dettaglio_territorio.csv"
            write_diagnostic(dest, pts, P, A, H, classes, diagnostics, ["edifici_interni"]*len(pts)); log.output(dest)
        if lost: log.warn("%d edifici senza strada carrabile entro 100 m (ignorati)", lost)
        eps = lambda v: v + 1e-3 * max(v.mean(), 1e-9); Pe, Ae, He = eps(Pe), eps(Ae), eps(He)
        xy = np.array([np.mean(net.getEdge(i).getShape(), axis=0) for i in ids])
        D = np.hypot(xy[:, None, 0] - xy[None, :, 0], xy[:, None, 1] - xy[None, :, 1])
        def kernel(w, beta):
            M = w[None, :] * np.exp(-D / beta); np.fill_diagonal(M, 0); return M / M.sum(1, keepdims=True)
        B = {c: CAT[c]["beta"] for c in CAT}
        K = {key: kernel(w, key[1]) for key, w in ((("A", B["pc"]), Ae), (("P", B["pc"]), Pe), (("A", B["lcv"]), Ae), (("H", B["hgv"]), He))}
        (xmin, ymin), (xmax, ymax) = net.getBBoxXY()
        near = lambda pos, m=SNAP["fascia_bordo_m"]: min(pos[0] - xmin, xmax - pos[0], pos[1] - ymin, ymax - pos[1]) < m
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
                        hw = rng.random() < (ANDATA[h] if commute else 0.5); o_w, d_w, kk = (Pe, Ae, ("A", B["pc"])) if hw else (Ae, Pe, ("P", B["pc"]))
                    elif cat == "lcv": o_w, d_w, kk = Ae, Ae, ("A", B["lcv"])
                    else: o_w, d_w, kk = He, He, ("H", B["hgv"])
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
