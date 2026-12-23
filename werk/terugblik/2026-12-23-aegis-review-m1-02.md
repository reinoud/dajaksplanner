# Terugblik Aegis, security-review M1-02 (log en databaserollen)

**Datum:** 2026-12-23
**Taak:** security-review van de gestagede wijziging voor M1-02 (#4), branch `feature/4-log-en-rollen`.

## Wat ging goed

De opdracht noemde de bronnen bij bestandsnaam, de bekende keuzes en wat ik in de dev-database mocht doen. Daardoor kon ik de rechten direct in `pg_class`, `pg_namespace` en `information_schema` controleren in plaats van ze uit de migratie af te leiden.

## Wat kon beter

De story en ADR-006 noemen alleen verboden veldnamen, niet de vorm van `gegevens`. Of een verboden veld ook genest kan voorkomen (een momentopname van een activiteit bij aanmaken) moest ik zelf inschatten.

## Wat deed je zelf goed

Rechten in de draaiende database bekeken in plaats van alleen de diff te lezen, en de review proportioneel gehouden: geen kolomrechten of `REVOKE TEMP` voorgesteld voor een handvol beheerders.

## Wat heb je onderweg zelf verbeterd

Eerst wilde ik een reproductie voor het geneste veld schrijven. De code is drie regels en laat het gedrag ondubbelzinnig zien, dus ik heb dat overgeslagen.

## Wat kan structureel beter in de opdracht of de afspraken

Zet in de opdracht: "Noem bij een filter op verboden velden of het ook geneste sleutels en andere schrijfwijzen moet afvangen, en voor welke actiecodes een momentopname van een heel object in `gegevens` komt."
