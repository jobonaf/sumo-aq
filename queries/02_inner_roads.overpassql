// 02_inner_roads - tutte le strade carrabili e di servizio del dominio annidato (senza sentieri, scale, piste ciclabili)
// bbox Overpass = sud,ovest,nord,est. Output: XML con nodi e tag (semafori compresi); le vie a cavallo del bordo restano intere.
// Registrazione: python scripts/register_extraction.py <file.osm> --name 02_inner_roads \
//     --query queries/02_inner_roads.overpassql --bbox 13.209,46.063,13.245,46.081   (W,S,E,N)
[out:xml][timeout:300][bbox:46.063,13.209,46.081,13.245];
way["highway"]["highway"!~"^(footway|path|steps|cycleway|pedestrian|bridleway|corridor|elevator|escalator|platform|proposed|construction)$"];
(._;>;);
out meta;
