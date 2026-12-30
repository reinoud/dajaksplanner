2026-12-30, Sentinel, herreview M4-03 (#161): herstel SEN-01, SEN-02 en AEG-01

## Wat ging goed
De opdracht noemde per punt het gewenste gedrag, de mutanten en de verwachte falende test. Daardoor was de toets kort en eenduidig. De mutantplugin uit de eerste review was herbruikbaar.

## Wat kon beter
Mijn eerste controlemutant laadde niet: de vervangen tekst `MAX_NAAM` kwam ook in de docstring voor, en de plugin eist precies één voorkomen. Dat gaf een INTERNALERROR en geen faalmelding.

## Wat deed je zelf goed
Naast de drie gevraagde mutanten heb ik `_afdrukbaar` per aanroepplek weggemuteerd (titel, titel met niveau, beschrijving); elke plek wordt door een test bewaakt. Vraag 2 heb ik met een fuzz van 20.000 tekenreeksen over alle codepunten getoetst tegen een kopie van `_tekst`, niet alleen op het oog, en nagegaan dat container en API hetzelfde Python-image gebruiken.

## Wat heb je onderweg zelf verbeterd
De controlemutant aangepast tot een unieke vervanging (`MAX_NAAM)`) en opnieuw gedraaid voordat ik de uitkomsten van de andere mutanten als bewijs telde.

## Wat kan structureel beter in de opdracht of de afspraken
Zet in de opdracht: "Kies voor de controlemutant een tekst die precies één keer in de functie staat, ook buiten de docstring, en tel uitkomsten pas als de controle faalt met FAILED."
Zet in de opdracht ook: "Noem bij een grens die in twee slices staat (container en API) beide waarden, zodat de reviewer een verschil niet zelf hoeft te ontdekken."
