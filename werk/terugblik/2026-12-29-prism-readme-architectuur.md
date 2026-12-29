Datum: 2026-12-29
Taak: README-diagram van de architectuur en schermafbeeldingen met een script (Prism)

## Wat ging goed

- De bestaande e2e-opzet (`live`, `stel_in`, `nodig_uit_in_scherm`) en de fixture `klok` volstonden. Het script is één testfunctie van ongeveer 40 regels plus de zaaigegevens.
- Twee runs gaven byte-gelijke PNG's (md5 vergeleken). Alle vijf blijven onder 180 kB, zonder extra compressietool.
- Het diagram is regel voor regel naast `docker-compose.yml` gelegd: netwerken per dienst, labels van de routers (entrypoints), profiel `integratie`, `BRON_URL`.

## Wat kon beter

- Het diagram is niet gerenderd: Mermaid-cli staat niet op de machine en ik heb geen code van buiten gehaald. De syntaxis is met de hand nagelopen; de GitHub-weergave moet nog bekeken worden.
- De eerste versie van het script had rommel (een inline `__import__`); ruff en nalezen hebben dat opgeruimd.
- De eerste mobiele afbeelding toonde alleen de uitleg boven het raster. Pas na het bekijken van de PNG zag ik dat.

## Wat deed je zelf goed

- Elke PNG bekeken voor oplevering, niet alleen de grootte gemeten.
- `/status` laat `lees_status` met de vaste klok draaien (monkeypatch), zodat hartslag en lezingen geen waarschuwing geven en de tijden niet verschuiven.
- Gegevens liggen op vaste datums bij een vaste klok in plaats van relatief aan vandaag.

## Wat heb je onderweg zelf verbeterd

- `pyotp.TOTP.now` volgt de vaste klok, zodat `stel_in` ongewijzigd bruikbaar bleef; na elk account gaat de klok 30 seconden vooruit.
- Activiteitscherm en mobiel kalenderscherm bijgesneden (clip) zodat het belangrijke deel in beeld staat.

## Wat kan structureel beter in de opdracht of de afspraken

- Zet in de opdracht: "De klok `klok` zet alleen `accounts.nu`; `app.beheer` gebruikt `datetime.now` voor `/status`. Noem per scherm welke tijdbron het gebruikt."
- Zet in de opdracht: "Mermaid-diagrammen worden vóór de commit gerenderd; noem het hulpmiddel of laat de regie in de GitHub-weergave kijken."
- Zet in de afspraken: "Een script dat schermen maakt, loopt na een wijziging van templates opnieuw; de PNG's horen in dezelfde pull request."
- Een kleine afwijking in de app, gevonden onderweg: `/status` rekent met `datetime.now(UTC)` en niet met `accounts.nu()`. Maak er een issue van als dat niet bewust is.
