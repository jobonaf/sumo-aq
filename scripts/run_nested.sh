#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Corsa completa a domini innestati a partire da tre file OSM gia' pronti.
#   bash scripts/run_nested.sh <cartella_di_lavoro> <cartella_osm> <dominio_annidato> [buffer_bordo_m=300]
#   <cartella_osm>      contiene roads.osm, inner_objects.osm, outer_landuse.osm (prodotti da osm_data.py o da make_synthetic_region.py)
#   <dominio_annidato>  riquadro "ovest,sud,est,nord" in gradi, oppure un file .toml con la sezione [inner] (es. config/domains.toml)
# Variabili d'ambiente: SKIP_ISOLATED=1 salta la corsa di controllo del dominio annidato isolato.
#   SCALE_OUTER, SCALE_INNER (default 1): moltiplicano i viaggi delle due zone;  SCENARIO: tipo di giorno (config/scenari.toml)
#   REROUTING_PROB, REROUTING_PERIOD: sostituiscono i valori di config/simulazione.toml (solo dominio annidato)
#   SUMO_AQ_CONFIG: cartella di configurazione (default config/); viene copiata in <cartella_di_lavoro>/config_usata
# Da lanciare dalla radice del repo. Ogni passo scrive un log in <cartella_di_lavoro>/logs/; gli script Python scrivono anche in logs/.
set -euo pipefail
[ $# -ge 3 ] || { sed -n '3,14p' "$0"; exit 2; }
SCEN=(); [ -n "${SCENARIO:-}" ] && SCEN=(--scenario "$SCENARIO")
W=$1; OSM=$2; S="$(cd "$(dirname "$0")" && pwd)"
if [[ "$3" == *.toml ]]; then BB=$(python3 -c "import tomllib;print(','.join(map(str,tomllib.load(open('$3','rb'))['inner']['bbox'])))"); else BB=$3; fi
for f in roads.osm inner_objects.osm outer_landuse.osm; do [ -f "$OSM/$f" ] || { echo "manca $OSM/$f"; exit 1; }; done
mkdir -p "$W/logs" "$W/nets" "$W/run/nested" "$W/run/isolated" "$W/out"
# copia della configurazione usata da questa corsa (tracciabilita'): tutti i passi leggono da qui
CONF_SRC="$(cd "${SUMO_AQ_CONFIG:-$S/../config}" && pwd)"; CONF_DST="$(cd "$W" && pwd)/config_usata"
if [ "$CONF_SRC" != "$CONF_DST" ]; then rm -rf "$CONF_DST"; cp -r "$CONF_SRC" "$CONF_DST"; fi
export SUMO_AQ_CONFIG="$CONF_DST"
(cd "$CONF_DST" && sha256sum * ) > "$W/logs/config.sha256"
cfg() { python3 "$S/conf.py" "$@"; }
BUF=${4:-$(cfg simulazione analisi.fascia_bordo_m)}
END=$(cfg simulazione simulazione.fine_s)
RR_Q=${REROUTING_PROB:-$(cfg simulazione simulazione.rerouting_quota)}; RR_P=${REROUTING_PERIOD:-$(cfg simulazione simulazione.rerouting_periodo_s)}
export SUMO_HOME=${SUMO_HOME:-$(python3 -c "import sumo; print(sumo.SUMO_HOME)")}; export PATH="$PATH:$SUMO_HOME/bin"
step() { # step <nome> <comando...>: esegue e registra comando, data, versione e output
  local n=$1; shift; local f="$W/logs/$(date -u +%Y%m%dT%H%M%SZ)_$n.log"
  { echo "# $n"; echo "# $(date -u +%FT%TZ)"; echo "# cmd: $*"; echo "# versione: $("${1##*/}" --version 2>&1 | head -1 || true)"; } > "$f"
  echo ">> $n"; "$@" >> "$f" 2>&1 || { echo "ERRORE nel passo $n (vedi $f)"; tail -5 "$f"; exit 1; }
}
# attribuzione OpenStreetMap (ODbL) nelle figure e in un file di licenza dei dati, tranne che per i dati sintetici
if grep -q 'osm_base="SYNTHETIC"' "$OSM/roads.osm"; then ATTR=""; else
  ATTR="Dati stradali: (c) OpenStreetMap contributors, ODbL - openstreetmap.org/copyright"
  printf '%s\n' "Le geometrie, i nomi e gli ID delle strade di questi risultati derivano da OpenStreetMap." "(c) OpenStreetMap contributors. Dati disponibili con licenza Open Database License (ODbL) 1.0: https://www.openstreetmap.org/copyright" "Le immagini sono 'Produced Works' ai sensi dell'ODbL (attribuzione obbligatoria); i file di dati con geometrie/ID OSM, se pubblicati, vanno resi disponibili con ODbL." > "$W/out/DATI_LICENZA.txt"
fi
NC=$(cfg simulazione rete.netconvert)
step 02_rete_completa netconvert --osm-files "$OSM/roads.osm" -o "$W/nets/full.net.xml" $NC
# Rete ampia: arterie principali e relativi raccordi/svincoli (*_link).
# I raccordi sono necessari per preservare la connettivita' tra le arterie.
OUTER_TYPES=$(cfg simulazione rete.tipi_rete_ampia); OUTER_TYPES=${OUTER_TYPES// /,}

step 03_rete_ampia netconvert \
  -s "$W/nets/full.net.xml" \
  --keep-edges.by-type "$OUTER_TYPES" \
  -o "$W/nets/outer.net.xml" \
  --no-warnings
step 04_rete_annidata netconvert -s "$W/nets/full.net.xml" --keep-edges.in-geo-boundary "$BB" -o "$W/nets/inner.net.xml" --no-warnings
step 05_flotta python3 "$S/fleet_multi.py" "$W/run"
cp "$W"/run/{routing_types,outputs,fleet}.add.xml "$W/run/nested/"; cp "$W"/run/{routing_types,outputs,fleet}.add.xml "$W/run/isolated/"
# dominio ampio: domanda, percorsi sulle arterie, ritaglio sul dominio annidato
step 06_domanda_ampia python3 "$S/domanda_esterna.py" --landuse "$OSM/outer_landuse.osm" --inner-objects "$OSM/inner_objects.osm" --net "$W/nets/outer.net.xml" --inner-bbox "$BB" --out "$W/run/outer.trips.xml" --scale "${SCALE_OUTER:-1}" ${SCEN[@]+"${SCEN[@]}"}
step 07_percorsi_ampi duarouter -n "$W/nets/outer.net.xml" --route-files "$W/run/outer.trips.xml" --additional-files "$W/run/routing_types.add.xml" -o "$W/run/outer.rou.xml" --ignore-errors --error-log "$W/logs/duarouter_outer_errori.txt" --no-warnings
step 08_ritaglio python3 "$SUMO_HOME/tools/route/cutRoutes.py" "$W/nets/inner.net.xml" "$W/run/outer.rou.xml" --orig-net "$W/nets/outer.net.xml" -o "$W/run/nested/routes_cut.rou.xml" --min-length 1
# dominio annidato: domanda locale senza viaggi di bordo
step 09a_domanda_locale python3 "$S/domanda_oraria.py" --objects "$OSM/inner_objects.osm" --net "$W/nets/inner.net.xml" --out "$W/run/nested/trips_local.xml" --ext 0 --scale "${SCALE_INNER:-1}" ${SCEN[@]+"${SCEN[@]}"}
step 10a_percorsi_locali duarouter -n "$W/nets/inner.net.xml" --route-files "$W/run/nested/trips_local.xml" --additional-files "$W/run/routing_types.add.xml" -o "$W/run/nested/routes_local.rou.xml" --ignore-errors --no-warnings
step 11a_flotta_locale python3 "$S/fleet_multi.py" --inject "$W/run/nested/routes_local.rou.xml"
step 11b_flotta_ritaglio python3 "$S/fleet_multi.py" --inject "$W/run/nested/routes_cut.rou.xml" --types-only
DIRS=(nested)
if [ "${SKIP_ISOLATED:-0}" != 1 ]; then   # corsa di controllo: dominio annidato da solo, con viaggi di bordo
  DIRS+=(isolated)
  step 09b_domanda_isolata python3 "$S/domanda_oraria.py" --objects "$OSM/inner_objects.osm" --net "$W/nets/inner.net.xml" --out "$W/run/isolated/trips.xml" --scale "${SCALE_INNER:-1}" ${SCEN[@]+"${SCEN[@]}"}
  step 10b_percorsi_isolata duarouter -n "$W/nets/inner.net.xml" --route-files "$W/run/isolated/trips.xml" --additional-files "$W/run/routing_types.add.xml" -o "$W/run/isolated/routes.rou.xml" --ignore-errors --no-warnings
  step 11c_flotta_isolata python3 "$S/fleet_multi.py" --inject "$W/run/isolated/routes.rou.xml"
fi
for d in "${DIRS[@]}"; do
  R=$([ "$d" = nested ] && echo "routes_local.rou.xml,routes_cut.rou.xml" || echo "routes.rou.xml")
  cat > "$W/run/$d/run.sumocfg" <<CFG
<configuration><input><net-file value="../../nets/inner.net.xml"/><route-files value="$R"/><additional-files value="outputs.add.xml"/></input>
<time><begin value="0"/><end value="$END"/></time><processing><ignore-route-errors value="true"/></processing></configuration>
CFG
  if [ "${DIAGNOSTICA:-0}" = 1 ]; then
    step 12_simulazione_$d sumo -c "$W/run/$d/run.sumocfg" --tripinfo-output "$W/run/$d/tripinfo.xml" --no-step-log --duration-log.statistics --no-warnings --device.rerouting.probability "$RR_Q" --device.rerouting.period "$RR_P"
  else
    step 12_simulazione_$d sumo -c "$W/run/$d/run.sumocfg" --no-step-log --duration-log.statistics --no-warnings --device.rerouting.probability "$RR_Q" --device.rerouting.period "$RR_P"
  fi
  grep -hE "Inserted:|Teleports:|^ Speed:|TimeLoss:" "$(ls -t "$W"/logs/*_12_simulazione_$d.log | head -1)" || true   # diagnosi rapida della congestione
  step 13_analisi_$d python3 "$S/analisi_oraria.py" "$W/nets/inner.net.xml" "$W/run/$d" "$W/out/$d" "$BUF" "$d" "$BB" "$ATTR"
done
if [ "${PLOT_DESCRITTIVI:-0}" = 1 ]; then
  step 14_plot_descrittivi python3 "$S/plot_descrittivi.py" --work "$W" --osm "$OSM"
fi
echo "fatto: risultati in $W/out/ ; log in $W/logs/ e logs/"
