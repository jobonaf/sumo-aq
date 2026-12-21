// 04_outer_landuse - usi del suolo residenziale/commerciale/industriale e grandi servizi (scuole, universita', ospedali) del dominio ampio
// E' la query piu' pesante: eseguirla per ultima. Se va in timeout, dividere la bbox in quattro quadranti (vedi docs/estrazioni_overpass.md).
// bbox Overpass = sud,ovest,nord,est.
// Registrazione: python scripts/register_extraction.py <file.osm> --name 04_outer_landuse \
//     --query queries/04_outer_landuse.overpassql --bbox 13.110,45.991,13.345,46.153   (W,S,E,N)
[out:xml][timeout:300][bbox:45.991,13.110,46.153,13.345];
(
  way["landuse"~"^(residential|commercial|retail|industrial)$"];
  way["amenity"~"^(school|university|college|hospital)$"];
);
(._;>;);
out meta;
