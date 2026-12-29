# Terugblik: sentinel, review #147 wekelijkse imagescan (2026-12-29)

## Wat ging goed
De opdracht noemde de bronnen, de proefimages en de verwachte exitcodes. De stappen uit de workflow waren letterlijk na te spelen in een script in de scratchpad, tegen een kopie van `.trivyignore`. De digests van `latest` en `0.4.0` waren met `docker buildx imagetools inspect` direct te vergelijken.

## Wat kon beter
De vraag "kloppen de documenten met de workflow" dekte niet of het voorgeschreven herstel werkt. Daar zat de belangrijkste bevinding: een nieuwe build lost een kwetsbaarheid in het basisimage niet op, want het basisimage staat vast op een digest en de Dockerfiles draaien geen `apt-get upgrade`. De eerste aanroep van actionlint faalde op een verkeerde vlag (`-color=never`); `-no-color` werkt.

## Wat deed je zelf goed
De bewering in de documentatie getoetst aan de Dockerfiles in plaats van aan de workflow alleen. Een ontbrekende tag ook gedraaid, zodat het gedrag zonder stabiele release met een exitcode vastligt en niet uit de documentatie van metadata-action hoeft te komen.

## Wat heb je onderweg zelf verbeterd
Bij de waiverproef ook een geldige waiver met `exp:` toegevoegd vóór de waiver zonder `exp:`, zodat vaststaat dat de controle alleen op de ontbrekende einddatum faalt.

## Wat kan structureel beter
Zet in de opdracht: "Toets bij documentatie die een herstel voorschrijft of dat herstel het probleem echt oplost, aan de bestanden die het raakt (Dockerfile, workflow), niet alleen of de tekst de workflow juist beschrijft."
