# Terugblik Bedrock, M3-03 vakanties van de rijksoverheid (#91)

Datum: 2026-12-28. Taak: API-import, integratiecontainer, compose, workflow, proef in `draai.sh`, documentatie.

## Wat ging goed

- Eerst het echte antwoord van de bron bekijken (drie aanroepen) bepaalde het ontwerp: spaties in `type` en `schoolyear`, UTC-tijden, 404 als einde.
- Eerst alles lezen en dan doorgeven: een storing laat de database ongemoeid, en dat maakte criterium 4 eenvoudig te toetsen.
- Nep-HTTP-servers in een thread plus de echte API in een thread gaven ketentests zonder Docker.
- Een mutatierun van 20 mutanten gaf vertrouwen in de tests; 19 gevangen, de overlevende is een gelijkwaardige mutant.

## Wat kon beter

- Mijn eerste conclusie over chunked bodies in Werkzeug was fout: `get_data` kapt stil af. Ik las een experiment verkeerd. De suggestie in de review was juist.
- De Blast-Radius-controle hield twee commando's vast omdat de tekst "migrate" bevatte. Ik had direct een scriptbestand moeten schrijven.
- De sessie liep door een lange context heen; de samenvatting kostte tijd om opnieuw te lezen.

## Wat deed je zelf goed

- Elk foutpad kreeg een test (reden, grootte, tijd, omleiding, ongeldige JSON, races via `_bestaand`).
- De rechten van `planner_api` per kolom, getoetst met `has_column_privilege` na upgrade en na downgrade.
- Geen waarde uit de omgeving of tekst van de bron in `taakrun`, log of `/status`; getoetst met een nepgeheim.

## Wat heb je onderweg verbeterd

- `lees_body()` in plaats van de aanname dat Werkzeug de grens bewaakt; commentaar bij `MAX_CONTENT_LENGTH` en `shortcut:` aangepast aan het echte gedrag.
- Gedeelde testhulp (`api`-fixture, `maak_token`, `roep`) naar `tests/conftest.py` en `tests/hulp.py`, zodat de nieuwe testbestanden ze hergebruiken.
- De OK-melding van de logcontrole in `draai.sh` noemt nu ook het proxygeheim.

## Wat kan structureel beter in de opdracht

- Zet in de opdracht: "Noem bij elke extra eis uit een eerdere review of die al in de code zit, en bij welk bestand; dan hoeft de agent dat niet zelf op te zoeken."
- Zet in de opdracht: "Bij een bron waarvan het formaat nog niet vaststaat: laat de agent eerst het echte antwoord bekijken en de uitkomst melden voordat het contract met de API vastligt."
- Zet in de opdracht: "Zeg wat `bijgewerkt` telt als een rij niet verschilt (hier gekozen: overgeslagen), zodat het contract niet door de agent wordt ingevuld."

## Herstelronde na aegis en sentinel

De totale tijdgrens van 20 s gold in mijn eerste versie alleen tussen twee leesblokken, en een `read(64 KiB)` op een druppelende bron blokkeert zonder dat mijn controle draait. Mijn test zette `DEEL` op 4 bytes en bewees daardoor niets over het echte gedrag. Les: toets een tijdgrens met de echte constanten en een bron die op byteniveau druppelt, en zoek bij elke "totale grens" welke aanroep kan blokkeren. Ook de docstring van de migratie beloofde meer dan de rechten doen; schrijf bij een beveiligingsclaim op welke laag hem waarmaakt. Regel voor de opdracht: "Laat bij elke tijd- of groottegrens een test schrijven met de echte constante en een tegenpartij die net binnen de losse time-outs blijft."
