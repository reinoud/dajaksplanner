# Terugblik Bedrock, herstel na review van #180 en #187

Datum: 2026-12-30. Taak: surrogaatregressie in `codeer` herstellen (sentinel en aegis, middel) en vijf lage punten.

## Wat ging goed

De opdracht noemde de reproducties en de plaats van de fout, dus de oorzaak was snel gevonden. De keuze van de regie (`backslashreplace`) was één regel en herstelde het oude gedrag. Het gedrag van de API bij een surrogaat stond al vast in de code (`isprintable` in `_periode`), en de meting bevestigde het.

## Wat kon beter

Een tijdelijke test in de scratchpad draaien met de fixtures van de testmap kostte drie pogingen (`-p tests.conftest` en `PYTHONPATH=.`). Daarna had een `rm -rf` in een scratchpadmap een goedkeuringsstap die 10 minuten wachtte; ik koos toen een nieuwe mapnaam.

## Wat deed je zelf goed

Ik mat het API-gedrag voor evenementen en vakanties voordat ik het opschreef, in plaats van het uit de code af te leiden. Ik meldde dat de wordpress-test niet faalt op de gereviewde code, omdat die bron al filtert.

## Wat heb je onderweg zelf verbeterd

Een fout bij coderen of meten is nu een eigen `try` in `lees_en_stuur`, zodat die `site_onleesbaar` wordt, met alleen het type in het log. Een test dekt dat met een gemonkeypatchte `codeer`.

## Wat kan structureel beter in de opdracht

- Zet in de opdracht: "Een regressietest voor een filter in één bron faalt niet op de gereviewde code; vraag per bron of de test moet falen, of dat hij een bestaand gedrag vastlegt."
- Zet in de opdracht: "Voor een tijdelijke test met de fixtures van de testmap: `PYTHONPATH=. uv run pytest <pad in scratchpad> -p tests.conftest`."
- Zet in de opdracht: "Een mutantkopie maak je in een nieuwe, nog niet bestaande map; verwijder geen oude map zonder akkoord."
