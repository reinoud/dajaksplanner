# Terugblik Aegis, securityreview M3-05 (#92)

Datum: 2026-12-28
Taak: securityreview van de gestagede wijziging voor M3-05, Evenementen van Uit Dordrecht.

## Wat ging goed

De opdracht noemde de bestanden die de beveiliging raken, de eerdere reviews van M3-03 en wat de regie al had getoetst. Daardoor kon ik de review beperken tot wat nieuw is: de parser, de API-route, migratie 0016 en de testopstelling.

## Wat kon beter

De tekst "elke uitzondering in de hoofdlus alleen als type gelogd" uit M3-03 geldt alleen voor het doorgeven aan de planner, niet voor het lezen. Met die formulering kon een lezer denken dat de hele lus is afgedekt. Dat bleek niet zo te zijn (AEG-05-01).

## Wat deed ik zelf goed

Ik heb de rechten na 0016 en na een downgrade naar 0015 zelf opgevraagd uit `information_schema`, en de vondst over de datum met een test in de scratchpad aangetoond. Dat ging sneller dan de bestaande test van de bouwer nalezen.

## Wat heb ik onderweg verbeterd

Ik ben van "bevat de except-tuple alles wat een parser kan opwerpen" overgestapt op de vraag wat er gebeurt met een uitzondering die toch ontsnapt. Daaruit volgde dat de hele koppeling stil blijft liggen.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Toets bij een parser van externe invoer of elke uitzondering die niet in de except-lijst staat, toch een `lezen-mislukt` geeft, en niet alleen of de bekende soorten zijn afgevangen."
