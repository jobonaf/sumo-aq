// 03_inner_objects - edifici, servizi, negozi, uffici e usi del suolo (poligoni) del dominio annidato: servono a costruire la domanda locale
// bbox Overpass = sud,ovest,nord,est.
// Registrazione: python scripts/register_extraction.py <file.osm> --name 03_inner_objects \
//     --query queries/03_inner_objects.overpassql --bbox 13.209,46.063,13.245,46.081   (W,S,E,N)
[out:xml][timeout:300][bbox:46.063,13.209,46.081,13.245];
(
  way["building"];
  way["amenity"];
  way["shop"];
  way["office"];
  way["landuse"];
);
(._;>;);
out meta;
