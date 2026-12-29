# Terugblik: review van #146 (logregels integratiecontainer)

Datum: 2026-12-29. Taak: review van de gestagede wijziging op `fix/146-log-status`, met mutanten.

## Wat ging goed

De opdracht noemde de functies, de nieuwe tests, de bestaande test en de drie mutanten bij naam. Daardoor kon ik direct gericht lezen en proeven. De keuzes van de regie die het issue niet noemt (500 als WARNING, dezelfde regel voor `lezen-mislukt`) stonden erbij, zodat ik die niet als afwijking hoefde te melden.

## Wat kon beter

De bestaande test `test_een_afwijzing_door_de_planner_wordt_gelogd_en_de_rest_gaat_door` telde alleen `status <n>` en ving de oorspronkelijke fout niet. Dat bleek pas bij mutant (a). Het draaiboek `werk/uitrol/2026-12-29-draaiboek-m3-11.md` regel 77 verwacht bij een ingetrokken token nog "niet bereikt of status 401"; dat is een gedateerd stuk en geen fout, maar een volgend draaiboek hoort de nieuwe regel te noemen.

## Wat deed ik zelf goed

Ik heb de mutanten als pytest-plugin in de scratchpad gezet: hij leest `integratie/__main__.py`, vervangt één regel in een kopie en zet alleen de `__code__` van de geraakte functie om. De plugin controleert dat de te vervangen tekst precies één keer voorkomt, zodat een mutant niet stil wegvalt. De nulmutant faalde zoals verwacht.

## Wat heb ik onderweg verbeterd

Ik heb gecontroleerd of Traefik een IP-allowlist heeft die zelf een 403 kan geven; die is er niet. Daarmee klopt de tabel: 401 ook voor een adres buiten de whitelist van het token, 403 alleen voor een ontbrekend recht (`app/api/__init__.py` regels 101 en 121).

## Wat kan structureel beter

Zet in de opdracht: "Noem bij een gewijzigde logregel ook de draaiboeken en beoordelingsdocumenten die de oude regel als verwachte uitkomst noemen (`grep` op de oude tekst in `documentatie/` en `werk/uitrol/`)."
