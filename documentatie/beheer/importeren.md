# De bestaande planning importeren

Eén keer, na de eerste lezing van WordPress, neemt een beheerder de bestaande planning over met `flask planning importeren`. Alleen ideeën komen binnen. Wat al op de site staat, komt via de lezing.

## Voor je begint

1. De eerste lezing van dajaks.nl is geslaagd. `integratie-wordpress` leest bij het starten en daarna elke `LEES_INTERVAL` minuten. `/status` toont de lezing van WordPress nog niet; draai de import gewoon: zonder geslaagde lezing weigert hij en verandert er niets.
2. Het bestand is JSON: een lijst van records. Elk record heeft deze velden:

| Veld | Inhoud |
|------|--------|
| `title` | tekst, 1 tot 100 tekens |
| `start`, `end` | datum als `JJJJ-MM-DD`; `end` niet voor `start`, hooguit 60 dagen |
| `t1`, `t2` | tijd als `UU:MM`, of beide leeg; op één dag ligt `t2` na `t1` |
| `allday` | `true` of `false`; bij `true` negeert de import `t1` en `t2` |
| `desc` | tekst, hooguit 2000 tekens |
| `level` | getal van 0 tot en met 3 |
| `cats`, `tags` | lijsten met namen uit de keuzelijsten van de site |
| `venue`, `org` | één naam, of leeg |
| `status` | `idee` of `site` |

Het bestand is hooguit 2 MiB en 1000 records groot. Extra velden negeert de import.
3. Zet het bestand tijdelijk op de server, buiten de repository en buiten de gedeelde mappen.

## Draaien

`web` heeft een alleen-lezen bestandssysteem met een tijdelijke `/tmp`. Stuur het bestand daarheen, draai de import en verwijder het bestand weer:

```
docker compose exec -T web sh -c 'cat > /tmp/planning.json' < planning.json
docker compose exec web flask planning importeren /tmp/planning.json
docker compose exec web rm /tmp/planning.json
```

De opdracht meldt het aantal geïmporteerde en overgeslagen records en hoeveel namen onbekend bleven (categorieën, tags, locaties, organisatoren). Elk idee krijgt soort `overig`, een lege commissie en status idee. De bewerker vult commissie en soort aan en kiest bij een onbekende naam zelf een waarde.

Verwijder daarna ook de kopie van het bestand op de server zelf. Het bestand hoort nooit in git.

## Hoe de koppeling op naam werkt

De import vergelijkt een naam zonder onderscheid in hoofdletters en overtollige spaties, want de namen in het bestand en op de site zijn door mensen getypt. Komt een naam in de lijst van de site twee keer voor (ook met andere hoofdletters), dan is hij dubbelzinnig en blijft het veld leeg. Een lege locatie of organisator in het bestand telt niet als onbekend; een lege of onbekende naam in `cats` of `tags` wel.

## Wanneer de opdracht weigert

| Melding | Oorzaak en actie |
|---------|------------------|
| "Er is nog geen geslaagde lezing van WordPress" | Wacht tot `integratie-wordpress` een lezing heeft gedaan (bij het starten, daarna elke `LEES_INTERVAL` minuten) en draai opnieuw. |
| "De planning is al geïmporteerd" | De import draait één keer; er is geen tweede. Nieuwe activiteiten voert een bewerker in. |
| "Record 17: het veld start is ongeldig" | Herstel record 17 (het zeventiende in de lijst) en draai opnieuw. Er is niets opgeslagen, ook niet van de records ervoor. De melding noemt nooit de inhoud, alleen het nummer en het veld. |
| "De planner werkt op dit moment de ideeën bij" | De worker draait; probeer het over een minuut opnieuw. |

## Het log

Een geslaagde import schrijft één regel `planning.geimporteerd` in het planningslog, met alleen aantallen: geïmporteerd, overgeslagen en onbekende namen per soort. Titels, namen en beschrijvingen staan er nooit in. Een mislukte import schrijft niets.
