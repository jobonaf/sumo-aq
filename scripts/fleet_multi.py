# SPDX-License-Identifier: Apache-2.0
"""Parco veicolare per categoria (auto, veicoli commerciali leggeri, pesanti) come vTypeDistribution SUMO/HBEFA4.
Scrive nella cartella indicata:
  fleet.add.xml          distribuzioni fleet_pc, fleet_lcv, fleet_hgv (con parametri dinamici diversi per categoria)
  routing_types.add.xml  tipi semplici pc/lcv/hgv con la vClass giusta, per il routing con duarouter
  outputs.add.xml        edgeData orari (emissioni e traffico) per categoria e totale
Uso:  python fleet_multi.py <cartella>             (scrive i tre file)
      python fleet_multi.py --inject <rotte.rou.xml>  (inserisce le distribuzioni e sostituisce type="pc|lcv|hgv" con fleet_*)
Quote: stima provvisoria, da sostituire con dati ACI/ISPRA/regionali (vedi README)."""
import re, sys
from pathlib import Path
import make_fleet

# -- auto: quote del parco FVG provvisorio (make_fleet.py)
PC = [(f"pc_{k}", p, f"HBEFA4/PC_{k.split('_',1)[0]}_{k.split('_',1)[1]}", {}) for k, p in make_fleet.fleet.items()]
PC.append(("pc_bev", make_fleet.ZERO, "HBEFA4/zero", {}))

# -- veicoli commerciali leggeri (N1-III diesel; ipotesi: parco piu' vecchio di quello delle auto)
LCV_EURO = {"Euro-3": 8, "Euro-4": 18, "Euro-5": 26, "Euro-6ab": 24, "Euro-6c": 2, "Euro-6d-temp": 11, "Euro-6d": 11}
LCV_ATTR = dict(vClass="delivery", length="5.5", width="2.0", height="2.0", accel="2.0", decel="4.2", maxSpeed="40")
LCV = [(f"lcv_{e}", p, f"HBEFA4/LCV_diesel_N1-III_{e}", LCV_ATTR) for e, p in LCV_EURO.items()]

# -- pesanti: rigidi (RT) e articolati (TT/AT); ipotesi sul parco italiano (molti Euro V)
HGV_TYPE = {   # classe HBEFA: (quota, parametri)
    "RT_le7.5t":      (0.40, dict(length="7.0",  width="2.3", height="3.0", accel="1.4", decel="4.0", maxSpeed="25")),
    "RT_gt7_5-12t":   (0.20, dict(length="8.5",  width="2.5", height="3.4", accel="1.2", decel="4.0", maxSpeed="25")),
    "RT_gt14-20t":    (0.15, dict(length="10.5", width="2.5", height="3.8", accel="1.1", decel="3.8", maxSpeed="25")),
    "TT_AT_gt28-34t": (0.25, dict(length="16.5", width="2.55", height="4.0", accel="1.0", decel="3.5", maxSpeed="25")),
}
HGV_EURO = {"Euro-III": 6, "Euro-IV_SCR": 8, "Euro-V_SCR": 28, "Euro-VI_A-C": 34, "Euro-VI_D-E": 24}
HGV = []
for t, (pt, attr) in HGV_TYPE.items():
    for e, pe in HGV_EURO.items():
        HGV.append((f"hgv_{t}_{e}", 100 * pt * pe / 100, f"HBEFA4/{t}_{e}", dict(vClass="truck", **attr)))

CATS = {"pc": PC, "lcv": LCV, "hgv": HGV}
ROUTING = {"pc": 'vClass="passenger"', "lcv": 'vClass="delivery" length="5.5"',
           "hgv": 'vClass="truck" length="10" maxSpeed="25"'}

def dist_xml():
    out = []
    for cat, members in CATS.items():
        tot = sum(m[1] for m in members)
        out.append(f'<vTypeDistribution id="fleet_{cat}">')
        for vid, p, ec, attr in members:
            a = {"vClass": "passenger", **attr}
            out.append(f'  <vType id="{vid}" probability="{p/tot*100:.4f}" emissionClass="{ec}" ' +
                       " ".join(f'{k}="{v}"' for k, v in a.items()) + "/>")
        out.append("</vTypeDistribution>")
    return "\n".join(out)

def outputs_xml():
    o = ["<additional>"]
    for cat, members in CATS.items():
        ids = " ".join(m[0] for m in members)
        o.append(f'  <edgeData id="emis_{cat}" type="emissions" period="3600" file="edgedata_emis_{cat}.xml" excludeEmpty="true" vTypes="{ids}"/>')
        o.append(f'  <edgeData id="traf_{cat}" period="3600" file="edgedata_traf_{cat}.xml" excludeEmpty="true" vTypes="{ids}"/>')
    o.append("</additional>")
    return "\n".join(o)

if __name__ == "__main__":
    if sys.argv[1] == "--inject":
        f = Path(sys.argv[2]); s = f.read_text()
        for c in CATS:
            s = re.sub(rf'(<vehicle [^>]*?)type="{c}"', rf'\1type="fleet_{c}"', s)
        s = re.sub(r'\s*<vType id="(pc|lcv|hgv)"[^>]*/>', "", s)          # tipi semplici usati solo per il routing
        if "--types-only" not in sys.argv:                                 # con piu' file di rotte la distribuzione va definita una volta sola
            s = re.sub(r'(<routes[^>]*>)', lambda m: m.group(1) + "\n" + dist_xml(), s, count=1)
        f.write_text(s)
    else:
        d = Path(sys.argv[1]); d.mkdir(parents=True, exist_ok=True)
        (d / "fleet.add.xml").write_text("<additional>\n" + dist_xml() + "\n</additional>\n")
        (d / "routing_types.add.xml").write_text("<additional>\n" + "\n".join(f'  <vType id="{c}" {a}/>' for c, a in ROUTING.items()) + "\n</additional>\n")
        (d / "outputs.add.xml").write_text(outputs_xml() + "\n")
