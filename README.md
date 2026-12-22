# sumo-aq: emissioni da traffico per ogni strada, ora per ora

Stima quanto NOx, PM e CO2 emette il traffico su ogni tratto di strada di una zona, ora per ora, usando solo dati aperti
(OpenStreetMap) e il simulatore di traffico [SUMO](https://sumo.dlr.de). Non servono matrici di traffico: i viaggi si ricavano da
edifici e usi del suolo.

Lavora con **due zone una dentro l'altra**: una grande con le sole strade principali, che porta il traffico di passaggio, e una piccola
e dettagliata dove leggi i risultati.

## 1. Cosa ti serve

- Linux (su Windows usa WSL), Python 3.11 o piu' recente, conda.
- Installazione:

      conda env create -f environment.yml
      conda activate sumo-aq

## 2. Provalo subito (circa 2 minuti, nessun download)

    bash examples/nested_synthetic/run.sh

Usa una regione fittizia solo per verificare che tutto giri. I risultati sono in `work/synthetic/out/`; guarda
`examples/nested_synthetic/confronto_annidata_vs_isolata.png` per vedere cosa cambia ricevendo il traffico dalla zona grande.

## 3. Usalo sulla tua zona

**Passo 1 - scegli le due zone.** Apri `config/domains.toml` e scrivi i due riquadri (ovest, sud, est, nord, in gradi): `[outer]` la zona
grande, `[inner]` quella di dettaglio, dentro la prima.

**Passo 2 - procurati i dati OpenStreetMap.** Servono tre file in `data/osm/`: `roads.osm`, `inner_objects.osm`, `outer_landuse.osm`.

- *Se puoi scaricare ~600 MB una volta sola:* `python scripts/osm_data.py config/domains.toml` scarica l'estratto regionale e li crea.
- *Altrimenti, da Overpass a pezzi:* `python scripts/overpass_fetch.py queries/01_outer_roads.overpassql`, e lo stesso per le altre query
  in `queries/`; prova piu' server in automatico e registra il risultato. Anche a mano da browser: `docs/estrazioni_overpass.md`.

**Passo 3 - lancia la corsa.**

    bash scripts/run_nested.sh work/mia_corsa data/osm config/domains.toml

Costruisce le strade, genera i viaggi di 24 ore, li simula e calcola le emissioni. Ogni passo scrive un log in `work/mia_corsa/logs/`.

**Passo 4 - leggi i risultati** in `work/mia_corsa/out/nested/`:

| File | Cosa contiene |
|---|---|
| `profili_orari.png` | per ogni ora: veicoli-km, NOx emesso, emissione per km e velocita', per auto, commerciali leggeri e pesanti |
| `mappe_ora_punta.png` | mappe di NOx e PM nell'ora di punta e della quota di NOx dei veicoli non auto |
| `emissioni_orarie_per_arco.csv` | una riga per strada, ora e categoria (NOx, PM, CO2 in grammi, veicoli, km) |
| `emissioni_giornaliere_per_arco.gpkg` | totali giornalieri per strada con geometria, da aprire in QGIS (anche `.csv`) |

La cartella `out/isolated/` e' una corsa di controllo senza la zona grande: serve a vedere quanto conta il traffico di passaggio.
Statistiche e mappe escludono una fascia di 300 m dal bordo (la colonna `in_core` dice quali strade sono incluse).

## 4. Cosa fa ogni pezzo

| Script | Cosa fa |
|---|---|
| `run_nested.sh` | lancia tutta la catena qui sotto, in ordine |
| `osm_data.py` | scarica l'estratto regionale OSM e ritaglia i tre file |
| `overpass_fetch.py` | scarica una query Overpass provando piu' server e la registra |
| `register_extraction.py` | registra un'estrazione e controlla che sia completa |
| `domanda_esterna.py` | genera i viaggi della zona grande (da usi del suolo) |
| `domanda_oraria.py` | genera i viaggi della zona di dettaglio (da edifici), 24 ore |
| `fleet_multi.py` | costruisce il parco veicolare da `config/flotta.csv` |
| `analisi_oraria.py` | dalle simulazioni ricava emissioni per strada e ora, grafici e mappe |
| `make_synthetic_region.py` | crea la regione fittizia per la prova |
| `osm_features.py`, `runlog.py` | funzioni di supporto: lettura dei dati OSM e log di ogni esecuzione |

Gli strumenti di SUMO (`netconvert`, `duarouter`, `cutRoutes.py`, `sumo`) costruiscono le strade, instradano i viaggi, ritagliano quelli
della zona grande sulla piccola e simulano. Come si incastrano: `docs/domini_innestati.md`.

## 5. Adattalo

| Vuoi cambiare | Dove |
|---|---|
| le due zone | `config/domains.toml` |
| viaggi al giorno, quota di bordo, distanze | `config/domanda.toml` |
| orari di punta e direzione dei viaggi | `config/profili_orari.csv` |
| parco veicolare | `config/flotta.csv` (quote) e `config/veicoli.toml` (parametri dei veicoli) |
| pesi per uso del suolo ed edifici | `config/territorio.toml` |
| rete, rerouting, fascia di bordo, fuso UTM | `config/simulazione.toml` |
| fascia di bordo esclusa | quarto argomento di `run_nested.sh`, in metri |
| quantita' di traffico, senza toccare il codice | `SCALE_OUTER=0.5 SCALE_INNER=0.5` davanti a `run_nested.sh` |
| tipo di giorno (estate, sabato, festivo) | `SCENARIO=...` e `config/scenari.toml`; vedi `docs/calibrazione.md` |

## Struttura

    config/     zone di lavoro
    scripts/    gli script (scripts/legacy: prime versioni semplici)
    queries/    query Overpass per le estrazioni a mano
    examples/   prova su dati fittizi
    docs/       approfondimenti: domini innestati, estrazioni Overpass, tracciabilita'

---

## Da sapere

**Stato.** La catena completa e' provata su dati fittizi. Su dati OpenStreetMap reali sono state provate solo versioni precedenti, con una
zona sola. Da provare: la corsa a due zone su dati reali, l'installazione con conda, Windows senza WSL.

**Risultati.**
- Viaggi, orari di punta e composizione del parco sono **ipotesi provvisorie** (parco FVG da statistiche ACI 2024): senza conteggi di
  traffico reali i valori assoluti non sono stime ufficiali. Con i conteggi si possono tarare i flussi (strumenti `routeSampler` e
  `Calibrator` di SUMO).
- I viaggi che partono o arrivano nella zona di dettaglio iniziano e finiscono sulle strade principali, non sugli edifici; la zona grande
  e' solo instradata, senza code.
- Il PM include scarico e non-scarico e SUMO non li separa; alcune classi di emissione hanno errori di fitting alti (vedi documentazione SUMO).
- I semafori ci sono solo se i dati OSM includono i tag dei nodi (le query del repo li includono).
- Il fuso UTM e' in `config/simulazione.toml` (33 = Friuli); `make_synthetic_region.py` genera sempre dati nel fuso 33.
- I dati della prova sono fittizi: una griglia generata a caso, senza relazione con luoghi reali, e i suoi numeri non sono stime di emissioni.

**Tracciabilita'.** Ogni script scrive in `logs/` comando, parametri, versioni, commit e checksum; le estrazioni a mano finiscono in
`data/raw/MANIFEST.tsv`. Quattro script (`osm_data.py`, `fleet_multi.py`, `analisi_oraria.py`, `legacy/`) non scrivono ancora il log
strutturato. Vedi `docs/tracciabilita.md`.

**Licenza** (sintesi, non consulenza legale). Codice con Apache License 2.0 (`LICENSE`, `NOTICE`): riuso e modifica liberi, anche commerciali.
SUMO e' richiamato come programma esterno e non e' incluso. Il repo non contiene dati OpenStreetMap; chi li usa deve citare
"(c) OpenStreetMap contributors" e ricordare la licenza ODbL: le immagini prodotte la riportano in automatico e le dichiarano in
`out/DATI_LICENZA.txt`; i file di dati con geometrie o ID OSM, se pubblicati, vanno rilasciati con ODbL.

**Citazione.** Da definire.
