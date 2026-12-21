// 05_inner_restrictions - (OPZIONALE, da provare) restrizioni di svolta del dominio annidato, con le vie e i nodi che le compongono
// Se la usi, unisci il risultato a roads.osm (vedi docs/estrazioni_overpass.md).
// bbox Overpass = sud,ovest,nord,est.
// Registrazione: python scripts/register_extraction.py <file.osm> --name 05_inner_restrictions \
//     --query queries/05_inner_restrictions.overpassql --bbox 13.209,46.063,13.245,46.081   (W,S,E,N)
[out:xml][timeout:300][bbox:46.063,13.209,46.081,13.245];
rel["type"="restriction"];
(._;>>;);
out meta;
