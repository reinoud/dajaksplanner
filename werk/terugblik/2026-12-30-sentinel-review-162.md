# Terugblik Sentinel, review M4-04 (#162 en #48)

**Datum:** 2026-12-30
**Taak:** review van de gestagede diff op `feature/162-keuzes`: dekking per criterium met mutanten, migratie `0019`, documentatie en de volledige suite.

## Wat ging goed

De opdracht noemde de toetsbasis, de ontwerpbesluiten, de afwijkingen van de bouwer en de omgeving. Daardoor kon de volledige suite direct starten (2567 geslaagd, 0 mislukt, 0 overgeslagen, 8 min 47 s) en liepen de mutanten intussen op een eigen database. De terugblik van bedrock wees precies de plekken aan die een mutant verdienden.

## Wat kon beter

De afwijking "alleen keuzes wijzigen zet `eigen_datum` niet aan" stond als vraag in de opdracht, terwijl ADR-016 v1.8.0 een besluit van de stakeholder vastlegt ("elke wijziging met de hand beschermt een idee"). Die botsing had vóór de review naar de stakeholder gekund; nu wordt het een blokkerend punt in de review. Een shellopdracht met een heredoc waarin de tekst van een migratieopdracht stond, werd door de commandocontrole tien minuten vastgehouden.

## Wat deed je zelf goed

Elke mutant draaide in een kopie zonder `.venv` en `.git`, met een basisrun in dezelfde opzet. Voor de migratie draaide ik upgrade naar head, downgrade naar 0018 en opnieuw upgrade op een wegwerpdatabase, en mat ik de rechten met `has_table_privilege` en `has_column_privilege`.

## Wat heb je onderweg zelf verbeterd

De eerste mutant op de opschoning (`organisator=Activiteit.organisator`) faalde om de verkeerde reden: hij las de kolom en gaf `permission denied`. Ik heb hem vervangen door het weghalen van de hele `UPDATE`, die de test op de juiste regel liet falen. Na een mislukte `DROP DATABASE` (verbinding nog in de pool) heb ik de wegwerpdatabase met `WITH (FORCE)` opgeruimd.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Wijkt de bouwer af van een besluit van de stakeholder in een ADR (zoals ADR-016 'elke wijziging met de hand beschermt een idee'), leg die afwijking dan vóór de review aan de stakeholder voor; de reviewer toetst anders tegen de ADR-tekst."

Zet in de opdracht: "Een test die een grens noemt (zoals `MAX_KEUZES`), gebruikt invoer die alleen door die grens wordt geweigerd."

Zet in de opdracht: "Schrijf tekstbestanden met het gereedschap Write, niet met een heredoc in de shell; tekst met een migratieopdracht wordt door de commandocontrole vastgehouden."
