# Terugblik Aegis, herreview herstel M1-03

Datum: 2026-12-23. Taak: herreview van het herstel op story M1-03 (inloggen met wachtwoord en TOTP, issue #5).

## Wat ging goed

Het herstel stond als losse diff klaar. Daardoor was de toets klein: vier punten, één functie met security-gewicht. De suite draaide in één keer groen op de eigen testdatabase.

## Wat kon beter

De opdracht vroeg of een onleesbaar geheim moet tellen als mislukte poging. Dat is een ontwerpvraag. Het antwoord stond niet in de story of de ADR, dus ik heb het zelf moeten afwegen.

## Wat deed ik zelf goed

Ik heb de omliggende code van `inloggen` gelezen en niet alleen de diff. Zo kon ik bevestigen dat de dummy-hash bij een onbekende naam ongewijzigd blijft en dat het `try`-blok alleen na een juist wachtwoord draait.

## Wat heb ik onderweg zelf verbeterd

Ik heb de aanroepers van `totp_geheim_voor` gecontroleerd (GET en POST van de uitnodiging, en het aanmaken van het account). Alle drie gebruiken dezelfde functie, dus de nieuwe context breekt de uitnodiging niet.

## Wat kan structureel beter in de opdracht of de afspraken

Zet in de opdracht: noem bij een herstel dat gedrag verandert ook het gewenste gedrag uit de story, zodat de reviewer toetst en niet hoeft te kiezen.
