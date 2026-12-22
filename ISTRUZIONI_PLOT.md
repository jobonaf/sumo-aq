# SUMO-AQ: figure descrittive e diagnostica

Patch per gli script del repository (versione degli allegati del 22 dicembre 2026).
Copiare `scripts/` nella radice del repository mantenendo gli altri file esistenti.

## Esecuzione

```bash
# Simulazione ordinaria: diagnostica aggregata sempre attiva
bash scripts/run_nested.sh work/mia_corsa data/osm config/domains.toml

# Simulazione con figure, senza tripinfo individuali
PLOT_DESCRITTIVI=1 bash scripts/run_nested.sh work/mia_corsa data/osm config/domains.toml

# Simulazione con tripinfo e CSV dettagliati, più figure
DIAGNOSTICA=1 PLOT_DESCRITTIVI=1 bash scripts/run_nested.sh work/mia_corsa data/osm config/domains.toml

# Rigenerare solo i grafici da una corsa già eseguita
python scripts/plot_descrittivi.py --work work/mia_corsa --osm data/osm
```

## Output

- `work/mia_corsa/diagnostica/{ampia,dettaglio}_territorio.csv`: aggregati per classe, sempre prodotti.
- `*_distanze.csv`: istogrammi a classi di 10 m, sempre prodotti.
- `*_dettaglio.csv`: singoli elementi e agganci, solo con `DIAGNOSTICA=1`.
- `work/mia_corsa/run/{nested,isolated}/tripinfo.xml`: solo con `DIAGNOSTICA=1`.
- `work/mia_corsa/out/descrizione/`: PNG, SVG e tabelle dei plot.

## Flotta (plot_flotta.py)

- `07_flotta_composizione` e `07_flotta_norme`: quote configurate in `flotta.csv` per norma Euro, alimentazione o tipo di pesante, entro ogni categoria (non è il campione estratto nella simulazione).
- `08_flotta_parametri`: parametri dei veicoli come li vede SUMO, inclusi i predefiniti non scritti in `veicoli.toml`.
- `09_flotta_fattori`: NOx, PM e CO₂ per veicolo-km nel nucleo della corsa annidata; dipendono da flotta e condizioni di traffico.

## Interpretazione e limiti

- P, A, H sono **potenziali territoriali ponderati**, non viaggi osservati o assegnati.
- La diagnostica `ampia` include anche gli edifici interni, aggregati sulle arterie esterne: **non sommare** i totali dei due domini.
- Il profilo delle partenze è la **domanda richiesta**, non il numero di veicoli effettivamente immessi nella rete. La sorgente esterna comprende viaggi che potrebbero non attraversare il dominio interno.
- Gli arrivi sono completamenti osservati da SUMO, disponibili solo con `tripinfo`; i viaggi non conclusi non vengono conteggiati.
- I veicoli-km derivano dagli output esistenti di `analisi_oraria.py` per il nucleo interno.
- La carta degli usi del suolo rappresenta poligoni OSM e può avere sovrapposizioni; le superfici non sono superfici nette di copertura.
- Il plot delle reti utilizza le categorie delle edge SUMO. La presenza di archi non dimostra la connettività.
- I plot sono generati offline, senza mappe di sfondo di terze parti; attribuzione OSM richiesta per pubblicazione.

## Verifiche

```bash
python -m compileall -q scripts
bash -n scripts/run_nested.sh
```

**Nota:** la patch ha superato i controlli di sintassi e prove di rendering su dati di test per i plot 04-06; non è stata eseguita sul cluster né sui dati OSM reali. Eseguire inizialmente su una corsa di prova.
