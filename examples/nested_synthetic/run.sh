#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Prova a domini innestati su dati SINTETICI (regione fittizia a griglia). Circa 80 s, nessun download.
# Uso (dalla radice del repo):  bash examples/nested_synthetic/run.sh [cartella_di_lavoro=work/synthetic]
set -euo pipefail
W=${1:-work/synthetic}; mkdir -p "$W/logs" "$W/osm"
python3 scripts/make_synthetic_region.py --out "$W/osm" > "$W/logs/01_dati_sintetici.log" 2>&1 && echo ">> 01_dati_sintetici"
BB=$(python3 -c "import json;print(','.join(map(str,json.load(open('$W/osm/domains.json'))['inner_bbox_WSEN'])))")
bash scripts/run_nested.sh "$W" "$W/osm" "$BB"
