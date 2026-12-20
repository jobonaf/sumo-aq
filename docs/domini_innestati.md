# Domini innestati

**Idea.** Un dominio ampio con le sole arterie fornisce il traffico di scambio al dominio annidato, di dettaglio. Il dominio annidato isolato
non vede il traffico che lo attraversa, quindi sottostima le arterie e soffre di effetti di bordo.

**Reti.** Un'unica conversione OSM produce `full.net.xml`; le due sottoreti si ricavano da essa con `netconvert -s` (per tipo di strada
la ampia, per riquadro geografico l'annidata), cosi' gli ID degli archi coincidono (requisito di `cutRoutes.py`).
Gli archi che attraversano il bordo restano interi: la rete annidata sporge dal riquadro nominale. La maschera dei grafici usa il riquadro
nominale (parametro dominio di `analisi_oraria.py`), non l'estensione della rete.

**Domanda.**
1. `domanda_esterna.py`: viaggi fra zone del dominio ampio (usi del suolo, e gli edifici interni come zone agganciate alle arterie), modello
   gravitazionale, 24 h, tre categorie. I viaggi fra zone interne al dominio annidato non si generano qui.
2. `duarouter` sulla rete ampia, poi `cutRoutes.py` ritaglia i percorsi sul dominio annidato (orari di ingresso stimati sulla rete ampia).
3. `domanda_oraria.py --ext 0`: viaggi interni edificio-edificio del dominio annidato, senza quote di bordo.
4. Simulazione sul dominio annidato con le due sorgenti insieme (prefisso `ext_` per gli ID dei viaggi del dominio ampio).

**Limiti noti (MVP).** I viaggi con un estremo dentro il dominio annidato finiscono/iniziano sulle arterie interne, non sugli edifici:
da rifinire redistribuendoli sugli edifici. Il dominio ampio e' solo instradato (percorsi a vuoto, senza simulare le code); la domanda
giornaliera e i profili sono ipotesi. Sul dataset sintetico i numeri servono a collaudare la catena, non a stimare emissioni.

**Prova su dati sintetici** (regione fittizia a griglia, nessuna relazione con luoghi reali): `bash examples/nested_synthetic/run.sh` (circa 80 s, nessun download).
