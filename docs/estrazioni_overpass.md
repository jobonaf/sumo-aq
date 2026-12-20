# Estrazioni OSM a pezzi (manuali, in attesa del cluster)

Un pezzo per query, per non andare in timeout; ognuno si registra subito dopo (vedi `docs/tracciabilita.md`).
Domini (modificabili): ampio S,W,N,E = 45.991,13.110,46.153,13.345; annidato 46.063,13.209,46.081,13.245.

| # | Nome | Contenuto | Formato | Query |
|---|---|---|---|---|
| 1 | `01_outer_roads` | arterie del dominio ampio | XML | `queries/01_outer_roads.overpassql` |
| 2 | `02_inner_roads` | tutte le strade del dominio annidato | XML | da scrivere |
| 3 | `03_inner_objects` | edifici, servizi, negozi, uffici, usi del suolo del dominio annidato | XML | da scrivere |
| 4 | `04_outer_landuse` | usi del suolo residenziale/commerciale/industriale del dominio ampio | XML | da scrivere |
| 5 | `05_inner_restrictions` | (opzionale) restrizioni di svolta del dominio annidato | XML | da scrivere |
| - | popolazione | sezioni di censimento ISTAT (non OSM) | GeoPackage/CSV | scaricare |

Se una query va in timeout: dividere la bbox in quattro quadranti e registrarli come `01a`...`01d`.
Nota: l'ordine della bbox e' S,W,N,E in Overpass e W,S,E,N in `register_extraction.py` e nei file di configurazione.

## Dopo le estrazioni: dai pezzi ai tre file attesi da `run_nested.sh`
Con `osmium` (provato su file OSM XML ordinati, senza duplicati dopo l'unione):

    mkdir -p data/osm
    osmium merge data/raw/01_outer_roads.osm data/raw/02_inner_roads.osm -o data/osm/roads.osm
    cp data/raw/03_inner_objects.osm data/osm/inner_objects.osm
    cp data/raw/04_outer_landuse.osm data/osm/outer_landuse.osm

Poi `bash scripts/run_nested.sh work/<nome> data/osm config/domains.toml` (vedi README).
