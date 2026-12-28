# Terugblik Sentinel, M3-10 route tokens en API

**Datum:** 2026-12-28 · **Taak:** checklist en route voor #97 in `documentatie/beheer/beoordeling-tokens-en-api.md`, elke stap één keer gedraaid

## Wat ging goed

Elke stap draaide op een eigen stack (`-p routem310`, eigen env-bestand, eigen imagetag en poort 8093), zodat de dev-stack en zijn data ongemoeid bleven. De curl-container `curlimages/curl:8.11.1` stond al lokaal; daarmee werkt elke API-stap vanaf het netwerk `koppeling` zonder iets te installeren. De schermen toetste ik met een klein HTTP-script (inloggen met wachtwoord en TOTP), ook de inlog van meer dan 10 minuten.

## Wat kon beter

Twee keer liep ik vast op mijn eigen proef: een proxygeheim van 31 tekens (de api start dan niet) en een `UPDATE` op `verloopt_op` die de check `geldigheid` weigert. Een `compose run` met `--build` en zonder `--no-deps` maakte `api` opnieuw aan, waardoor de eerste lezing mislukte. Een opruimscript met `rm` bleef 10 minuten hangen op de commandocontrole; de scratchpadbestanden zijn blijven staan (alleen nepwaarden van een verwijderde database).

## Wat deed ik zelf goed

Ik draaide de commando's zoals ze in het document staan en paste het document aan waar de volgorde in de praktijk niet werkte: het netwerk `buiten` bestaat pas na de eerste `run`, dus blok E start de container eerst zonder nepbron (dat geeft meteen de stap `site_onbereikbaar`). Ook de volgorde van B3, B4 en C4 heb ik omgezet, zodat het token voor de whitelistproef nog actief is.

## Wat heb ik onderweg verbeterd

De shellfuncties zijn zsh-veilig gemaakt (geen woordsplitsing op een variabele), nadat een eerste proef in zsh alle argumenten als één naam doorgaf.

## Wat kan structureel beter in de opdracht

- Zet in de opdracht: "Draai een route op een eigen compose-project met `--env-file` in de scratchpad, een eigen imagetag en een eigen poort; de dev-stack mist mogelijk nieuwe sleutels in `.env`."
- Zet in de opdracht: "Een opruimscript met `rm` wordt tegengehouden; ruim alleen containers, volumes en images op en laat scratchpadbestanden staan."
- Zet in de opdracht: "Shellcommando's voor de stakeholder moeten in zsh werken; toets ze met `zsh -c`."
