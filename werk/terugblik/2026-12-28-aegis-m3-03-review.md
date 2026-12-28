# Terugblik aegis, securityreview M3-03 (#91)

Datum: 2026-12-28. Taak: securityreview van de gestagede wijziging voor M3-03, vakanties van de rijksoverheid.

## Wat ging goed

De opdracht noemde de bestanden die de beveiliging raken, de leidende ADR's en wat de regie al had getoetst. Daardoor kon ik direct naar de open vragen. De fixtures `gemigreerde_db` en `als_rol` maakten de rechtencontrole van `planner_api` in een paar minuten mogelijk (15 queries, alle met de verwachte uitkomst).

## Wat kon beter

De test `test_een_antwoord_dat_druppelt_stopt_na_de_totale_tijd` zet `DEEL` op 4 bytes en stuurt blokken van precies 4 bytes. Daarmee slaagt hij, terwijl de echte container met blokken van 64 KiB bij een druppelende bron niet stopt. Een monkeypatch op de grootte van het leesblok verborg de fout. Ik had dat eerder kunnen zien door eerst de test te lezen en daarna pas de code.

## Wat deed ik zelf goed

Ik heb de claim van 20 seconden niet uit de code afgeleid maar met een eigen druppelende server getoetst, met de echte waarden van `TIMEOUT` en `DEEL`. Ook de route van het token naar een traceback heb ik met een nepgeheim aangetoond in plaats van aangenomen.

## Wat heb ik onderweg verbeterd

Eerst wilde ik `SELECT (id)` op `taakrun` als overbodig recht melden, omdat een INSERT zonder RETURNING ook zonder dat recht slaagt. SQLAlchemy voegt bij een Core-INSERT op PostgreSQL zelf `RETURNING id` toe voor de primaire sleutel. Dat punt heb ik daarom laten vallen.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Een test voor een time-out of grens gebruikt de echte waarden van het leesblok (`DEEL`) en de grens; verlaag alleen de tijd, en laat de nepbron kleiner druppelen dan het leesblok."

Zet in de opdracht: "Een integratiecontainer vangt elke uitzondering in de hoofdlus en logt alleen het type; een test met een tokenbestand van twee regels toont dat het token niet in het log komt."
