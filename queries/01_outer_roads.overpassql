// 01_outer_roads - rete stradale principale del dominio ampio (Udine, circa +-9 km)
// Output: XML con nodi e tag (semafori compresi). bbox Overpass = sud,ovest,nord,est
// Registrazione: python scripts/register_extraction.py <file.osm> --name 01_outer_roads \
//     --query queries/01_outer_roads.overpassql --bbox 13.110,45.991,13.345,46.153   (W,S,E,N)
[out:xml][timeout:300][bbox:45.991,13.110,46.153,13.345];
way["highway"~"^(motorway|trunk|primary|secondary|tertiary)(_link)?$"];
(._;>;);
out meta;
