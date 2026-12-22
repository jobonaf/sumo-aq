#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Domanda del dominio AMPIO (solo arterie): viaggi fra zone (usi del suolo) con modello gravitazionale, per 24 h e categoria.
Il dominio annidato entra come insieme di zone (gli edifici interni, agganciati alle arterie piu' vicine); i viaggi fra zone interne
non sono generati qui (li produce il dominio annidato). Poi: duarouter sulla rete ampia e cutRoutes sul dominio annidato.
Uso: python scripts/domanda_esterna.py --landuse outer_landuse.osm --inner-objects inner_objects.osm --net outer.net.xml \\
        --inner-bbox W,S,E,N --out trips.xml [--seed 42] [--scale 1.0]"""
import argparse, sys
from pathlib import Path
import numpy as np, sumolib
from shapely.geometry import LineString, Point, box
from shapely.strtree import STRtree
sys.path.insert(0, str(Path(__file__).parent))
import conf
from runlog import RunLog
from scenari import load_scenario
from osm_features import projector, load_ways, building_features, landuse_features
from diagnostica_territorio import write as write_diagnostic

PROFILE, ANDATA = conf.profiles("base")
CAT = {c: dict(n=conf.get("domanda", f"ampia.{c}.viaggi"), ext=conf.get("domanda", f"ampia.{c}.quota_bordo"),
               beta=conf.get("domanda", f"ampia.{c}.distanza_m")) for c in conf.CATS}
SNAP = conf.get("domanda", "aggancio.ampia")

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--landuse", required=True); ap.add_argument("--inner-objects", required=True); ap.add_argument("--net", required=True)
    ap.add_argument("--inner-bbox", required=True, help="W,S,E,N in gradi"); ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=42); ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--scenario", default=""); ap.add_argument("--scenarios-file", default=str(conf.DIR / "scenari.toml"))
    a = ap.parse_args()
    with RunLog("domanda_esterna", params=vars(a), inputs=[a.landuse, a.inner_objects, a.net, conf.DIR / "domanda.toml", conf.DIR / "profili_orari.csv", conf.DIR / "territorio.toml"]) as log:
        rng = np.random.default_rng(a.seed)
        factors, profiles, commute = load_scenario(a.scenario, a.scenarios_file, PROFILE)
        net = sumolib.net.readNet(a.net); proj = projector(net)
        W_, S_, E_, N_ = map(float, a.inner_bbox.split(","))
        (ix0, iy0), (ix1, iy1) = proj(W_, S_), proj(E_, N_)
        # --- zone: usi del suolo esterni + edifici del dominio annidato
        zp, ZP, ZA, ZH, zc = landuse_features(load_ways(a.landuse), proj, exclude=box(ix0, iy0, ix1, iy1), with_classes=True)
        bp, BP, BA, BH, bc = building_features(load_ways(a.inner_objects), proj, with_classes=True)
        pts = np.vstack([zp, bp]); P = np.concatenate([ZP, BP]); A = np.concatenate([ZA, BA]); H = np.concatenate([ZH, BH])
        inner = np.r_[np.zeros(len(zp), bool), np.ones(len(bp), bool)]
        log.info("zone esterne %d, edifici interni %d; P tot %.0f k m2, A tot %.0f k m2", len(zp), len(bp), P.sum() / 1e3, A.sum() / 1e3)
        # --- aggancio alle arterie (rete ampia): solo archi nella componente fortemente connessa
        def reach(starts, nxt):
            seen, st = set(starts), list(starts)
            while st:
                for m in nxt(st.pop()):
                    if m not in seen: seen.add(m); st.append(m)
            return seen
        pas = [e for e in net.getEdges() if e.getFunction() == "" and e.allows("passenger")]
        out_ = lambda e: [m for m in e.getOutgoing() if m.allows("passenger") and m.getFunction() == ""]
        inc_ = lambda e: [m for m in e.getIncoming() if m.allows("passenger") and m.getFunction() == ""]
        best = set()
        for e in pas:
            if e in best: continue
            c = reach([e], out_) & reach([e], inc_)
            if len(c) > len(best): best = c
        fwd, bwd = reach(best, out_), reach(best, inc_)
        ids = [e.getID() for e in pas if e in best]; ix = {i: k for k, i in enumerate(ids)}
        xy = np.array([np.mean(net.getEdge(i).getShape(), axis=0) for i in ids])
        # ogni zona si distribuisce su tutti gli archi ordinari entro un raggio (no autostrade, superstrade e raccordi)
        def ordinary(i):
            t = (net.getEdge(i).getType() or "").split(".")[-1]
            return not (t.startswith(("motorway", "trunk")) or t.endswith("_link"))
        eligible = np.array([k for k, i in enumerate(ids) if ordinary(i)])
        tree = STRtree([LineString(net.getEdge(ids[k]).getShape()) for k in eligible])
        Pe, Ae, He = (np.zeros(len(ids)) for _ in range(3)); diagnostics = []
        for z, p in enumerate(pts):
            cand = tree.query(Point(p), predicate="dwithin", distance=SNAP["raggio_edifici_m"] if inner[z] else SNAP["raggio_usi_suolo_m"])
            if len(cand) == 0: cand = [tree.nearest(Point(p))]
            ks = eligible[cand]
            Pe[ks] += P[z] / len(ks); Ae[ks] += A[z] / len(ks); He[ks] += H[z] / len(ks)
            dists = [tree.geometries[int(i)].distance(Point(p)) for i in cand]
            diagnostics.append((True, min(dists), ids[int(ks[0])]))
        dest = Path(a.out).parent.parent / "diagnostica/ampia_territorio.csv"
        write_diagnostic(dest, pts, P, A, H, zc + bc, diagnostics, ["landuse_esterno"]*len(zp) + ["edifici_interni"]*len(bp)); log.output(dest)
        log.info("archi su cui si agganciano le zone: %d di %d", int((Pe + Ae + He > 0).sum()), len(ids))
        eps = lambda v: v + 1e-3 * max(v.mean(), 1e-9); Pe, Ae, He = eps(Pe), eps(Ae), eps(He)
        in_inner_edge = (xy[:, 0] >= ix0) & (xy[:, 0] <= ix1) & (xy[:, 1] >= iy0) & (xy[:, 1] <= iy1)
        log.info("archi arteria %d (componente connessa), di cui dentro il dominio annidato %d", len(ids), int(in_inner_edge.sum()))
        D = np.hypot(xy[:, None, 0] - xy[None, :, 0], xy[:, None, 1] - xy[None, :, 1])
        def kernel(w, beta):
            M = w[None, :] * np.exp(-D / beta); np.fill_diagonal(M, 0)
            M[np.ix_(in_inner_edge, in_inner_edge)] = 0               # i viaggi interni al dominio annidato non si generano qui
            s = M.sum(1, keepdims=True); s[s == 0] = 1; return M / s
        B = {c: CAT[c]["beta"] for c in CAT}
        K = {key: kernel(w, key[1]) for key, w in ((("A", B["pc"]), Ae), (("P", B["pc"]), Pe), (("A", B["lcv"]), Ae), (("H", B["hgv"]), He))}
        (xmin, ymin), (xmax, ymax) = net.getBBoxXY()
        near = lambda pos, m=SNAP["fascia_bordo_m"]: min(pos[0] - xmin, xmax - pos[0], pos[1] - ymin, ymax - pos[1]) < m
        ent = [e for e in pas if e in bwd and near(e.getFromNode().getCoord())]; ext = [e for e in pas if e in fwd and near(e.getToNode().getCoord())]
        we = np.array([e.getLaneNumber() * e.getSpeed() for e in ent]); wx = np.array([e.getLaneNumber() * e.getSpeed() for e in ext])
        log.info("ingressi %d, uscite %d sul bordo del dominio ampio", len(ent), len(ext))
        choice = lambda w: rng.choice(len(w), p=w / w.sum())
        trips = []
        for cat, c in CAT.items():
            hourly = rng.multinomial(int(c["n"] * a.scale * factors[cat]), np.array(profiles[cat]) / sum(profiles[cat]))
            for h, nh in enumerate(hourly):
                for _ in range(nh):
                    t = h * 3600 + rng.uniform(0, 3600); ext_trip = rng.random() < c["ext"]
                    if cat == "pc":
                        hw = rng.random() < (ANDATA[h] if commute else 0.5); o_w, d_w, kk = (Pe, Ae, ("A", B["pc"])) if hw else (Ae, Pe, ("P", B["pc"]))
                    elif cat == "lcv": o_w, d_w, kk = Ae, Ae, ("A", B["lcv"])
                    else: o_w, d_w, kk = He, He, ("H", B["hgv"])
                    if not ext_trip:
                        o = choice(o_w); d = rng.choice(len(ids), p=K[kk][o]) if K[kk][o].sum() > 0 else choice(d_w); trips.append((t, cat, ids[o], ids[d]))
                    elif rng.random() < .5: trips.append((t, cat, ent[choice(we)].getID(), ids[choice(d_w)]))
                    else: trips.append((t, cat, ids[choice(o_w)], ext[choice(wx)].getID()))
        trips.sort(); Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        with open(a.out, "w") as f:
            f.write("<routes>\n")
            for k, (t, cat, o, d) in enumerate(trips): f.write(f'  <trip id="ext_{cat}_{k}" type="{cat}" depart="{t:.2f}" from="{o}" to="{d}"/>\n')
            f.write("</routes>\n")
        log.info("viaggi: %s", {c: sum(1 for t in trips if t[1] == c) for c in CAT}); log.output(a.out)


if __name__ == "__main__":
    main()
