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
import conf

_V = conf.toml("veicoli")
CATS = {c: [] for c in conf.CATS}                    # categoria -> [(id, quota, classe di emissione, attributi)]
for r in conf.table("flotta.csv"):
    if r["categoria"] not in CATS or r["veicolo"] not in _V["veicolo"]:
        sys.exit(f"flotta.csv: categoria o veicolo sconosciuto in {r}")
    CATS[r["categoria"]].append((r["id"], float(r["quota"]), r["classe"], _V["veicolo"][r["veicolo"]]))
if not all(CATS.values()): sys.exit("flotta.csv: ogni categoria (pc, lcv, hgv) deve avere almeno un veicolo")
ROUTING = {c: " ".join(f'{k}="{v}"' for k, v in _V["routing"][c].items()) for c in conf.CATS}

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
