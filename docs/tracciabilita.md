# Tracciabilita'

Regole del repo (ogni esecuzione deve poter essere ricostruita):

1. **Ogni script** apre un `RunLog` (`scripts/runlog.py`) e scrive in `logs/` due file per esecuzione, mai sovrascritti:
   `<data>_<script>.log` (testo) e `<data>_<script>.json` (riassunto) con riga di comando, parametri, versioni
   (python, sumo, netconvert, duarouter, osmium), commit git (e se ci sono modifiche non committate), host,
   SHA-256 di input e output, durata ed esito (`ok`, `interrotto`, `errore` con traceback).
2. **Dati grezzi** in `data/raw/`, trattati come immutabili. Le estrazioni manuali si registrano con
   `scripts/register_extraction.py`: copia il file e la query, controlla che l'estrazione non sia incompleta
   (timeout o memoria esaurita di Overpass), legge la data dei dati (`osm_base`) e aggiunge una riga a
   `data/raw/MANIFEST.tsv` (bbox, conteggi, semafori, SHA-256, server, note).
3. **Dati derivati** (reti, rotte, output SUMO) si rigenerano dagli script; i semi casuali sono parametri e finiscono nel log.
4. Stato dei retrofit: collegati a `RunLog` `register_extraction.py`, `make_synthetic_region.py`, `domanda_esterna.py`, `domanda_oraria.py`;
   da collegare `osm_data.py`, `fleet_multi.py`, `analisi_oraria.py`, `emissioni_per_arco.py`.
5. Gli script di shell (`examples/*/run.sh`) registrano ogni passo in `<cartella>/logs/` con comando, data, versione dello strumento e output.
