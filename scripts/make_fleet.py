# SPDX-License-Identifier: Apache-2.0
"""Composizione provvisoria del parco autovetture FVG (2024) come vTypeDistribution SUMO/HBEFA4.
Uso:  python make_fleet.py fleet.add.xml            (scrive il file additional)
      python make_fleet.py --inject pm.rou.xml      (inserisce la distribuzione nel file di rotte e assegna type="fleet")
Quote in % del parco; ipotesi esplicite nei commenti del file generato."""
import re, sys

# (carburante, classe Euro) -> quota %. Totali di riga: petrol-like 51.6, diesel 41.4, ibride 6.5, elettriche 0.5
# Euro 0 mappata su Euro-1 (HBEFA4 non ha Euro 0); GPL e metano trattati come benzina; ibride come benzina Euro-6d.
EURO6 = {"Euro-6ab": .25, "Euro-6c": .15, "Euro-6d-temp": .30, "Euro-6d": .30}   # ipotesi sulla ripartizione Euro 6
def block(fuel, e1, e2, e3, e4, e5, e6):
    d = {f"{fuel}_Euro-1": e1, f"{fuel}_Euro-2": e2, f"{fuel}_Euro-3": e3,
         f"{fuel}_Euro-4": e4, f"{fuel}_Euro-5": e5}
    for k, w in EURO6.items():
        d[f"{fuel}_{k}"] = e6 * w
    return d
fleet = {}
fleet.update(block("petrol", 5.5, 3.6, 5.4, 11.0, 6.0, 20.1))
fleet.update(block("diesel", 1.5, 2.0, 3.0, 11.0, 10.0, 13.9))
fleet["petrol_Euro-6d"] += 6.5          # ibride
ZERO = 0.5                               # elettriche

def dist_xml():
    out = ['<vTypeDistribution id="fleet">']
    for k, p in fleet.items():
        fuel, eu = k.split("_", 1)
        out.append(f'  <vType id="{k}" probability="{p:.3f}" vClass="passenger" emissionClass="HBEFA4/PC_{fuel}_{eu}"/>')
    out.append(f'  <vType id="bev" probability="{ZERO:.3f}" vClass="passenger" emissionClass="HBEFA4/zero"/>')
    out.append('</vTypeDistribution>')
    return "\n".join(out)

if __name__ == '__main__':
    assert abs(sum(fleet.values()) + ZERO - 100) < 1e-6, sum(fleet.values()) + ZERO
    if sys.argv[1] == "--inject":
        f = sys.argv[2]; s = open(f).read()
        s = re.sub(r'(<vehicle (?![^>]*\btype=))', r'\1type="fleet" ', s)
        s = re.sub(r'(<routes[^>]*>)', r'\1\n' + dist_xml().replace('\\', r'\\') , s, count=1)
        open(f, "w").write(s)
    else:
        open(sys.argv[1], "w").write("<additional>\n" + dist_xml() + "\n</additional>\n")
