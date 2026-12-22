#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Caratterizzazione della flotta: composizione (classi HBEFA4), parametri dinamici effettivi dei veicoli e fattori di emissione
risultanti. Usa la configurazione copiata nella corsa (config_usata).
Uso: python scripts/plot_flotta.py --work work/mia_corsa --out work/mia_corsa/out/descrizione"""
import argparse, csv, os, re, sys
from pathlib import Path
import numpy as np


def stage(classe):
    """(norma Euro, gruppo) da una classe HBEFA4."""
    c = classe.split("/", 1)[1]
    if c == "zero": return "Elettrico", "elettrico"
    euro, rest = re.search(r"Euro-(.*)$", c).group(1), c.split("_Euro-")[0]
    if rest.startswith("PC_"): group = {"petrol": "benzina (e assimilati)", "diesel": "diesel"}.get(rest[3:], rest[3:])
    elif rest.startswith("LCV_"): group = "diesel"
    else: group = rest
    return "Euro " + euro.replace("_", " "), group


ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6}
def stage_key(s):
    if s == "Elettrico": return (99, 0)
    head, sub = re.match(r"(\d+|[IV]+)(.*)", s[5:]).groups()
    order = {"": 0, "ab": 1, "c": 2, "d-temp": 3, "d": 4}
    return (ROMAN.get(head) or int(head), order.get(sub, sub and 9), sub)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--work", required=True); ap.add_argument("--out", required=True); a = ap.parse_args()
    w, out = Path(a.work), Path(a.out); out.mkdir(parents=True, exist_ok=True)
    used = w / "config_usata"
    if used.is_dir(): os.environ["SUMO_AQ_CONFIG"] = str(used.resolve())
    import conf, fleet_multi                                       # dopo aver scelto la cartella di configurazione
    import matplotlib.pyplot as plt
    from plot_common import CATS, save

    # ---- 07: composizione per categoria (norma Euro x alimentazione o tipo di veicolo)
    fig, axs = plt.subplots(3, 1, figsize=(11, 11.5))
    rows, broad = [], {}
    for ax, c in zip(axs, conf.CATS):
        members = fleet_multi.CATS[c]; tot = sum(m[1] for m in members)
        share = {}
        for _, q, ec, _a in members:
            s, g = stage(ec); share[(s, g)] = share.get((s, g), 0) + 100 * q / tot
        stages = sorted({s for s, _ in share}, key=stage_key); groups = sorted({g for _, g in share})
        bottom = np.zeros(len(stages))
        for g in groups:
            v = np.array([share.get((s, g), 0) for s in stages]); ax.bar(stages, v, bottom=bottom, label=g); bottom += v
        for i, b in enumerate(bottom): ax.text(i, b + .4, f"{b:.1f}", ha="center", fontsize=8)
        ax.set_title(CATS[c]); ax.set_ylabel("% della categoria"); ax.set_ylim(0, bottom.max() * 1.18)
        ax.legend(frameon=False, fontsize=8, loc="upper left")
        rows += [(c, s, g, round(v, 3)) for (s, g), v in sorted(share.items(), key=lambda kv: (stage_key(kv[0][0]), kv[0][1]))]
        broad[c] = {}
        for (s, _), v in share.items():
            n = stage_key(s)[0]; k = "Elettrico" if n == 99 else "Euro 0-3" if n <= 3 else f"Euro {n}"
            broad[c][k] = broad[c].get(k, 0) + v
    fig.suptitle("Composizione del parco configurato (quote entro ogni categoria)"); fig.tight_layout()
    save(fig, out, "07_flotta_composizione")
    with (out / "07_flotta_composizione.csv").open("w", newline="") as f:
        wr = csv.writer(f); wr.writerow(["categoria", "norma", "gruppo", "quota_percento"]); wr.writerows(rows)

    fig, ax = plt.subplots(figsize=(9, 3.6)); left = np.zeros(3)
    for k, col in zip(("Euro 0-3", "Euro 4", "Euro 5", "Euro 6", "Elettrico"), ("#8c2d04", "#e6550d", "#fdae6b", "#74a9cf", "#31a354")):
        v = np.array([broad[c].get(k, 0) for c in conf.CATS]); ax.barh([CATS[c] for c in conf.CATS], v, left=left, color=col, label=k)
        for i, (l, x) in enumerate(zip(left, v)):
            if x >= 6: ax.text(l + x / 2, i, f"{x:.0f}%", ha="center", va="center", fontsize=9, color="white" if k in ("Euro 0-3", "Euro 4") else "black")
        left += v
    ax.invert_yaxis(); ax.set_xlim(0, 100); ax.set_title("Confronto fra categorie per norma Euro")
    ax.legend(ncol=5, frameon=False, loc="upper center", bbox_to_anchor=(.5, -.1), fontsize=9)
    save(fig, out, "07_flotta_norme")

    # ---- 08: parametri dinamici effettivi (compresi i valori predefiniti di SUMO)
    import traci
    net, add = w / "nets/inner.net.xml", w / "run/fleet.add.xml"
    if net.exists() and add.exists():
        sumo = str(Path(os.environ["SUMO_HOME"]) / "bin/sumo") if os.environ.get("SUMO_HOME") else "sumo"
        reps = {}                                                   # un rappresentante per categoria e insieme di parametri
        for c in conf.CATS:
            for vid, q, ec, attr in fleet_multi.CATS[c]:
                name = CATS[c] if c != "hgv" else re.sub(r"^hgv_|_Euro.*$", "", vid)
                reps.setdefault(name, vid)
        traci.start([sumo, "-n", str(net), "-a", str(add), "--no-step-log", "--no-warnings"])
        t = traci.vehicletype
        getters = [("lunghezza_m", t.getLength), ("larghezza_m", t.getWidth), ("altezza_m", t.getHeight), ("accelerazione_ms2", t.getAccel),
                   ("decelerazione_ms2", t.getDecel), ("velocita_max_kmh", lambda i: 3.6 * t.getMaxSpeed(i)), ("tau_s", t.getTau),
                   ("distanza_min_m", t.getMinGap)]
        table = {name: [g(vid) for _, g in getters] for name, vid in reps.items()}
        traci.close()
        keys = list(conf.toml("veicoli")["veicolo"])
        explicit = {name: conf.toml("veicoli")["veicolo"].get(k, {}) for name, k in
                    ((n, n if n in keys else {CATS["pc"]: "pc", CATS["lcv"]: "lcv"}.get(n)) for n in table)}
        attr_of = ["length", "width", "height", "accel", "decel", "maxSpeed", "tau", "minGap"]
        labels = ["Lunghezza [m]", "Larghezza [m]", "Altezza [m]", "Accelerazione [m/s²]", "Decelerazione [m/s²]", "Velocità massima [km/h]", "Tau [s]", "Distanza minima [m]"]
        fig, axs = plt.subplots(2, 4, figsize=(15, 8), sharey=True); names = list(table)
        for j, (ax, lab) in enumerate(zip(axs.flat, labels)):
            vals = [table[n][j] for n in names]; setc = [attr_of[j] in explicit[n] for n in names]
            ax.barh(names, vals, color=["#4c78a8" if s else "#bdbdbd" for s in setc]); ax.set_title(lab, fontsize=10)
            for i, v in enumerate(vals): ax.text(v, i, f" {v:.3g}", va="center", fontsize=8)
            ax.set_xlim(0, max(vals) * 1.22)
        axs[0, 0].invert_yaxis()
        fig.suptitle("Parametri dei veicoli usati da SUMO (blu: impostati in veicoli.toml; grigio: predefiniti di SUMO)"); fig.tight_layout()
        save(fig, out, "08_flotta_parametri")
        with (out / "08_flotta_parametri.csv").open("w", newline="") as f:
            wr = csv.writer(f); wr.writerow(["veicolo"] + [g[0] for g in getters]); wr.writerows([n] + [round(v, 3) for v in table[n]] for n in names)
    else:
        print("08: mancano nets/inner.net.xml o run/fleet.add.xml, salto i parametri")

    # ---- 09: fattori di emissione risultanti dalla simulazione (nucleo)
    runs = [(d, w / f"out/{d}/emissioni_orarie_per_arco.csv") for d in ("nested",)]
    for d, path in runs:
        if not path.exists(): print(f"09: manca {path}, salto i fattori"); continue
        s = {c: dict(vkm=0, NOx_g=0, PMx_g=0, CO2_g=0) for c in conf.CATS}
        with path.open(newline="") as f:
            for r in csv.DictReader(f):
                if r["in_core"].lower() in ("true", "1"):
                    for k in s[r["cat"]]: s[r["cat"]][k] += float(r[k])
        fig, axs = plt.subplots(1, 3, figsize=(12, 3.8))
        for ax, (k, lab) in zip(axs, (("NOx_g", "NOx [g/veicolo-km]"), ("PMx_g", "PM [g/veicolo-km]"), ("CO2_g", "CO₂ [g/veicolo-km]"))):
            v = [s[c][k] / s[c]["vkm"] if s[c]["vkm"] else 0 for c in conf.CATS]
            ax.bar(["Auto", "Leggeri", "Pesanti"], v, color=["#4c78a8", "#f2a93b", "#c0392b"]); ax.set_title(lab, fontsize=10)
            for i, x in enumerate(v): ax.text(i, x, f"{x:.3g}", ha="center", va="bottom", fontsize=9)
            ax.set_ylim(0, max(v) * 1.18 or 1)
        fig.suptitle("Fattori di emissione medi risultanti nella corsa (nucleo, 24 h)"); fig.tight_layout()
        save(fig, out, "09_flotta_fattori")


if __name__ == "__main__":
    main()
