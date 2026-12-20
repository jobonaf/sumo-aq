# Emissioni da traffico per arco con SUMO (Friuli Venezia Giulia)

Questo repo stima le **emissioni da traffico stradale (NOx, PM, CO2, CO, HC) per ogni tratto di strada, ora per ora**, simulando il
traffico con [SUMO](https://sumo.dlr.de) e usando solo dati aperti (OpenStreetMap). Funziona con **due domini innestati**: un dominio
ampio con le sole arterie, che fornisce il traffico di scambio a un dominio piu' piccolo e dettagliato in cui si leggono i risultati.

Non servono matrici di traffico: la domanda si costruisce dagli edifici e dagli usi del suolo OSM. Se hai conteggi o matrici reali, vedi
"Ipotesi e limiti".

## Cosa ottieni

Per ogni corsa, in `<cartella_di_lavoro>/out/<nested|isolated>/`:

| File | Contenuto |
|---|---|
| `profili_orari.png` | per ora e per categoria (auto, commerciali leggeri, pesanti): veicoli-km, NOx emesso, fattore di emissione, velocita' media |
| `mappe_ora_punta.png` | mappe del NOx e del PM nell'ora di punta e della quota di NOx dei veicoli non auto, senza la fascia di bordo |
| `emissioni_orarie_per_arco.csv` | una riga per arco, ora e categoria: `NOx_g`, `PMx_g`, `CO2_g` (grammi), `entered` (veicoli), `vkm`, `in_core` |
| `emissioni_giornaliere_per_arco.gpkg` / `.csv` | totali giornalieri per arco con geometria (apribile in QGIS): per categoria, per km di strada, ora di punta, `in_core` |

`in_core` = l'arco sta a piu' di 300 m dal bordo del dominio (parametro modificabile): **statistiche e mappe usano solo questi archi**
perche' i tratti vicini al bordo risentono di cio' che il modello non vede.

## Stato e cosa e' stato provato

- **Provato:** tutta la catena su dati sintetici (circa 80 s) e, in versioni precedenti degli script, su estratti OSM reali di
  Palmanova e Udine con un solo dominio.
- **Non ancora provato:** la corsa a domini innestati su dati OSM reali; l'installazione con `conda env create`; Windows nativo (usare WSL).
- Provato con: Linux, Python 3.12, SUMO 1.29.0 (da `pip`), osmium-tool 1.16.

## Installazione

    conda env create -f environment.yml && conda activate sumo-aq

Serve `osmium` (pacchetto `osmium-tool`) solo per ritagliare i dati OSM da un estratto regionale; per la prova sintetica non serve.
SUMO si trova da solo se installato con `pip install eclipse-sumo`; altrimenti impostare `SUMO_HOME`.

## Prima prova (2 minuti, nessun download)

    bash examples/nested_synthetic/run.sh

Genera una regione fittizia, costruisce le reti, simula 24 h con e senza il dominio ampio e produce i risultati in `work/synthetic/out/`.
Apri `examples/nested_synthetic/confronto_annidata_vs_isolata.png` per vedere cosa cambia quando il dominio annidato riceve il traffico di scambio.

> **Nota sui dati sintetici.** La regione della prova e' una **griglia fittizia**: strade, edifici e usi del suolo sono generati a caso
> (seme fisso) e **non rappresentano alcun luogo reale**, Udine compresa. Le coordinate (46.0625 N, 13.2346 E) sono state scelte solo perche' cadono
> nel fuso UTM 33 usato dagli script. La prova collauda la catena; i suoi numeri **non sono stime di emissioni**.

## Usarlo su dati reali

**1. Dati OSM.** Servono tre file in `data/osm/`: `roads.osm` (arterie del dominio ampio + tutte le strade del dominio annidato),
`inner_objects.osm` (edifici, servizi, usi del suolo del dominio annidato), `outer_landuse.osm` (usi del suolo del dominio ampio).
I due riquadri si definiscono in `config/domains.toml` (ordine ovest, sud, est, nord, in gradi). Due modi per ottenerli:

- *Da estratto regionale* (consigliato se hai spazio e banda, ~600 MB una tantum): `python scripts/osm_data.py config/domains.toml`
  scarica l'estratto Geofabrik (con ripresa e controllo md5) e lo ritaglia.
- *Da query Overpass a pezzi* (se non puoi scaricare l'estratto): vedi `docs/estrazioni_overpass.md` e `queries/`;
  ogni estrazione si registra con `scripts/register_extraction.py` (controlla che non sia incompleta e annota data dei dati e checksum).

**2. Corsa.**

    bash scripts/run_nested.sh work/mia_corsa data/osm config/domains.toml

Argomenti: cartella di lavoro, cartella dei file OSM, dominio annidato (riquadro `W,S,E,N` oppure il `.toml`), buffer di bordo in metri
(opzionale, 300). `SKIP_ISOLATED=1` salta la corsa di controllo senza dominio ampio.

**3. Risultati** in `work/mia_corsa/out/` (vedi tabella sopra). I log di ogni passo sono in `work/mia_corsa/logs/` e `logs/`.

## Come funziona

1. Una sola rete SUMO completa da `roads.osm`; da questa si ricavano la **rete ampia** (solo primarie, secondarie, terziarie) e la **rete
   annidata** (riquadro): gli ID degli archi coincidono.
2. **Domanda ampia** (`domanda_esterna.py`): viaggi fra zone con modello gravitazionale, 24 h, tre categorie; percorsi sulle arterie
   (`duarouter`) e ritaglio sul dominio annidato (`cutRoutes.py`).
3. **Domanda locale** (`domanda_oraria.py`): viaggi edificio-edificio nel dominio annidato.
4. **Flotta** (`fleet_multi.py`): classi di emissione HBEFA4 per auto, commerciali leggeri e pesanti.
5. **Simulazione** SUMO con le due sorgenti di traffico e **analisi** (`analisi_oraria.py`).

Dettagli e limiti dell'innesto: `docs/domini_innestati.md`.

## Cosa cambiare per il tuo caso

| Voglio cambiare | Dove |
|---|---|
| i due domini | `config/domains.toml` |
| viaggi al giorno, quote di bordo, distanze tipiche, profili orari | costanti `CAT` e `PROFILE` in `scripts/domanda_oraria.py` e `domanda_esterna.py` |
| composizione del parco (carburante, classe Euro, pesanti) | `scripts/make_fleet.py` (auto) e `scripts/fleet_multi.py` (commerciali, pesanti) |
| fascia di bordo esclusa | quarto argomento di `run_nested.sh` |
| zona fuori dal FVG | il fuso UTM 33 e' fissato in `osm_features.projector` e in `analisi_oraria.py` |

## Ipotesi e limiti da conoscere

- Domanda, profili orari e parco veicolare sono **ipotesi provvisorie** (parco FVG da dati ACI 2024). Con conteggi di traffico reali
  si possono tarare i flussi (`routeSampler`, `Calibrator` di SUMO); con la tabella carburante x classe Euro si sostituisce la flotta.
- La rete ampia e' solo instradata (senza code); i viaggi con un estremo dentro il dominio annidato iniziano o finiscono sulle arterie.
- Il PM di HBEFA4 e' somma di scarico e non-scarico e non e' separabile in SUMO; gli errori di fitting di alcune classi sono alti
  (vedi la documentazione SUMO).
- I semafori arrivano dai tag dei nodi OSM: con dati Overpass in formato `out geom` (che non li include) mancano; usare l'XML con `out meta`, come nelle query del repo.

## Tracciabilita'

Ogni script Python scrive in `logs/` un `.log` e un `.json` con comando, parametri, versioni, commit git, checksum di input e output;
`run_nested.sh` registra ogni passo. Le estrazioni manuali finiscono in `data/raw/MANIFEST.tsv`. Dettagli in `docs/tracciabilita.md`.

## Struttura

    config/domains.toml         domini e sorgente dati
    queries/                    query Overpass delle estrazioni manuali
    scripts/                    osm_data, register_extraction, run_nested.sh, domanda_*, fleet_multi, analisi_oraria, runlog, ...
    scripts/legacy/             versioni semplici delle prime prove
    examples/nested_synthetic/  prova su dati sintetici
    docs/                       domini innestati, estrazioni Overpass, tracciabilita'

## Problemi frequenti

- `manca osmium`: installare `osmium-tool` (conda-forge, apt o brew).
- `sumo: command not found`: `pip install eclipse-sumo` oppure impostare `SUMO_HOME` e aggiungere `$SUMO_HOME/bin` al `PATH`.
- Molti viaggi non instradati (`logs/duarouter_*_errori.txt`): rete troppo ritagliata o archi non collegati; controllare i riquadri.
- Estrazione Overpass incompleta: `register_extraction.py` la rifiuta; dividere la query in quadranti.

## Licenza e dati di terze parti

*Sintesi pratica, non consulenza legale.*

- **Codice del repo: Apache License 2.0** (`LICENSE`, `NOTICE`). Puoi riusarlo, modificarlo e ridistribuirlo anche a scopo commerciale;
  basta conservare gli avvisi di licenza e indicare le modifiche.
- **SUMO** (EPL-2.0, con GPL-2.0+ come alternativa) e' richiamato come programma esterno: non e' incluso ne' modificato, quindi non
  impone nulla al codice di questo repo. Chi ridistribuisce SUMO stesso segue la sua licenza.
- **OpenStreetMap** (ODbL 1.0): il repo non contiene dati OSM (`data/` e' ignorata da git). Chi li usa deve citare
  "(c) OpenStreetMap contributors" e indicare che sono disponibili con ODbL. In pratica:
  - le **immagini** prodotte (PNG) sono "Produced Works": si possono licenziare come si vuole, ma con attribuzione;
    `run_nested.sh` la scrive nelle figure e in `out/DATI_LICENZA.txt` quando i dati non sono sintetici;
  - i **file di dati** con geometrie, nomi o ID OSM (CSV, GeoPackage), se pubblicati, sono con ogni probabilita' database derivati:
    vanno resi disponibili con ODbL (condivisione alle stesse condizioni). In caso di dubbio, pubblicarli sotto ODbL;
  - l'**uso interno** (nella propria organizzazione, senza distribuirli a terzi) non e' uso pubblico.
- **Dati sintetici** generati dal repo: Apache-2.0.
- **Composizione del parco veicolare**: stime provvisorie da statistiche pubbliche ACI; citare la fonte se riusate.

Se sviluppi il codice nell'ambito di un incarico presso un ente, verifica con l'ufficio competente a chi spettano i diritti e se la
pubblicazione e' autorizzata, prima di rendere pubblico il repo.

## Citazione

Da definire (titolo del repo, autori, eventuale DOI).
