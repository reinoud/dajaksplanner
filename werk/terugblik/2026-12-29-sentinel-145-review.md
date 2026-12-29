# Terugblik Sentinel, review #145

Datum: 2026-12-29
Taak: review van de gestagede wijziging voor issue #145 (netwerkcontrole in `bijwerken.md`, tekst over `buiten`).

## Wat ging goed

De opdracht noemde de vier vragen, de werkmap, de scratchpad en de proef van de regie. Daardoor kon ik elke vraag direct met één opdracht toetsen. De keuze voor het draaiboek stond met reden in de opdracht, zodat ik die niet zelf hoefde te reconstrueren.

## Wat kon beter

De proef van de regie gebruikte netwerken die compose zelf aanmaakt. Op de server zijn `voorkant` en `koppeling` extern. Ik heb de proef daarom herhaald met twee vooraf aangemaakte netwerken (`external: true`). De uitkomst is gelijk, maar de proef van de regie dekte de serversituatie niet letterlijk.

## Wat deed ik zelf goed

Ik keek ook naar het geval zonder het netwerk `koppeling` (geen profiel `integratie`). De opdracht geeft dan één regel en een fout met exitcode 1. Bij de vergelijking van `docker compose config` verving ik het pad van de werkmap en gaf ik een vaste projectnaam mee, zodat alleen de inhoud telde. Ik controleerde eerst dat de compose-bestanden geen `env_file` hebben, zodat `config` geen echte `.env` kon inlezen.

## Wat heb ik onderweg verbeterd

Eerst wilde ik de letterlijke opdracht ook tegen de netwerken van de dev-stack draaien. Dat liet ik weg: de proef met eigen namen toont hetzelfde en laat de dev-stack ongemoeid.

## Wat kan structureel beter

Zet in de opdracht: "Speel een netwerkcontrole na met netwerken die vooraf met `docker network create` zijn aangemaakt en in compose `external: true` hebben, zoals op de server."
