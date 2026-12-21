# Estrazioni OSM a mano (Overpass), a pezzi

Quando non puoi scaricare l'estratto regionale: quattro query (piu' una opzionale), una alla volta per evitare i timeout.
I riquadri sono quelli di `config/domains.toml` (zona grande: S,W,N,E = 45.991, 13.110, 46.153, 13.345; zona di dettaglio:
46.063, 13.209, 46.081, 13.245). Per cambiarli, modifica la riga `[out:xml]...[bbox:...]` di ogni query.

## Tre modi per scaricare

1. **Con lo script (PC o cluster, consigliato):** prova i server in sequenza, scarta le risposte di errore o incomplete e registra il risultato.

       python scripts/overpass_fetch.py queries/01_outer_roads.overpassql

   Ripeti per le altre query. Il nome del file e la bbox si ricavano dalla query; `--endpoints URL,URL` cambia l'elenco dei server.
2. **Dal browser, senza overpass-turbo:** `python scripts/overpass_fetch.py queries/01_outer_roads.overpassql --print-url` stampa l'indirizzo
   completo da incollare nella barra del browser; il server risponde con l'XML, da salvare come `.osm` e poi registrare (punto 3 sotto).
   Server pubblici usati (dagli appunti d'uso del progetto; disponibilita' non verificata): `overpass-api.de`, `overpass.kumi.systems`,
   `overpass.osm.jp`, `api.openstreetmap.fr/oapi`, `overpass.osm.ch`. In caso di errore 429 o timeout: cambia server o dividi la bbox.
3. **A mano con overpass-turbo:** come qui sotto.

## A mano con overpass-turbo, per ogni query

1. Apri [overpass-turbo.eu](https://overpass-turbo.eu), incolla la query e premi **Esegui**.
2. **Esporta** -> dati OSM grezzi dell'API (non il GeoJSON) e salva il file con il nome indicato qui sotto (`.osm`).
3. Registralo (controlla che non sia incompleto e annota data dei dati e checksum):

       python scripts/register_extraction.py FILE.osm --name <nome> --query queries/<nome>.overpassql --bbox W,S,E,N

   Il comando esatto e' scritto in testa a ogni query. Attenzione all'ordine: in Overpass la bbox e' S,W,N,E, nello script e' W,S,E,N.

## Le query

| Ordine | Nome (file `.osm`) | Contenuto |
|---|---|---|
| 1 | `01_outer_roads` | strade principali della zona grande |
| 2 | `02_inner_roads` | tutte le strade carrabili della zona di dettaglio |
| 3 | `03_inner_objects` | edifici, servizi, negozi, uffici, usi del suolo della zona di dettaglio |
| 4 | `04_outer_landuse` | usi del suolo e grandi servizi della zona grande (la piu' pesante: per ultima) |
| 5 | `05_inner_restrictions` | opzionale: restrizioni di svolta della zona di dettaglio |

I testi sono in `queries/`.

## Se una query va in timeout

Dividi la zona in quattro quadranti e lancia la stessa query quattro volte, cambiando solo la bbox. Registra i pezzi come `01a`...`01d`
(stesso `--query`). Per la zona grande (S,W,N,E):

| Quadrante | bbox Overpass | `--bbox` per lo script (W,S,E,N) |
|---|---|---|
| a (sud-ovest) | 45.991, 13.110, 46.072, 13.2275 | 13.110, 45.991, 13.2275, 46.072 |
| b (sud-est) | 45.991, 13.2275, 46.072, 13.345 | 13.2275, 45.991, 13.345, 46.072 |
| c (nord-ovest) | 46.072, 13.110, 46.153, 13.2275 | 13.110, 46.072, 13.2275, 46.153 |
| d (nord-est) | 46.072, 13.2275, 46.153, 13.345 | 13.2275, 46.072, 13.345, 46.153 |

Provare anche un altro server dalle impostazioni di overpass-turbo o riprovare in un'ora meno trafficata.

## Dai pezzi ai tre file che servono

    mkdir -p data/osm
    osmium merge data/raw/01_outer_roads.osm data/raw/02_inner_roads.osm -o data/osm/roads.osm
    cp data/raw/03_inner_objects.osm data/osm/inner_objects.osm
    cp data/raw/04_outer_landuse.osm data/osm/outer_landuse.osm

Con i quadranti: `osmium merge data/raw/01a_outer_roads.osm data/raw/01b_outer_roads.osm ... data/raw/02_inner_roads.osm -o data/osm/roads.osm`
(vie e nodi ripetuti fra pezzi vicini vengono uniti senza duplicati). Per includere le restrizioni di svolta aggiungi
`data/raw/05_inner_restrictions.osm` all'elenco di `osmium merge`.

Poi: `bash scripts/run_nested.sh work/mia_corsa data/osm config/domains.toml`.

*Le query e `overpass_fetch.py` non sono stati provati su un server Overpass reale (dall'ambiente di sviluppo non e' raggiungibile): `overpass_fetch.py` e' stato collaudato con server simulati (errore 429, timeout dichiarato nel file, risposta valida). Se qualcosa non funziona, segnalalo.*
