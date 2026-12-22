# Calibrazione

## 1. Prima di tutto: niente blocchi
Dopo ogni simulazione `run_nested.sh` stampa veicoli inseriti, teleport, velocita' media (m/s) e tempo perso. Con velocita' prossime a zero,
prova `SCALE_OUTER` e `SCALE_INNER` a 0.25, 0.5 e 1. Se si blocca anche a 0.25, il problema e' nella rete (incroci, semafori stimati):
rilancia `sumo` senza `--no-warnings` e guarda dove avvengono i teleport.
Il ricalcolo dei percorsi (`REROUTING_PROB`) agisce solo sul dominio annidato: i percorsi del dominio ampio restano i piu' brevi.

## 2. Conteggi (procedura da costruire)
`routeSampler.py` di SUMO ricampiona percorsi candidati per riprodurre i conteggi orari per arco:

    python $SUMO_HOME/tools/routeSampler.py -r outer.rou.xml -d conteggi.xml --edgedata-attribute entered -o outer_cal.rou.xml \
        --mismatch-output mismatch.xml

Va fra i passi 07 e 08, una categoria per volta; i conteggi interni richiedono un secondo passaggio sulla zona di dettaglio.
Manca lo script che associa i conteggi (coordinate, direzione, ora) agli ID degli archi, e il comando non e' ancora stato provato in questa catena.
Verifica con la statistica GEH (criterio comune: GEH < 5 su almeno l'85% delle sezioni), tenendo alcuni conteggi fuori dalla taratura.

## 3. Tipi di giorno
In `config/scenari.toml`. I fattori vanno ricavati da conteggi continui. Le emissioni annue sono la somma dei risultati di ogni tipo di giorno
moltiplicati per il numero di giorni di quel tipo.
