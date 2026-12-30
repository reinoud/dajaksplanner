# Terugblik Sentinel, review #175 (evenementen op titel)

**Datum:** 2026-12-30
**Taak:** review vóór commit van `feature/175-titels`: tests tegen de definition of done, documentatie tegen de code, gevolgen voor `tests/proxy/draai.sh`, volledige suite, route uit het issue.

## Wat ging goed

De opdracht noemde de proxyproef expliciet. Daardoor las ik `tests/proxy/nepbron.py` naast `draai.sh` en zag ik dat de nepbron alleen `categories=` herkent. Een kopie van de nepbron op 127.0.0.1 liet het gevolg in een paar seconden zien, zonder Docker-stack: de standaardzoekvraag krijgt 404 en de lezing wordt `site_geweigerd`. De suite (2207 geslaagd) liep in één keer.

## Wat kon beter

De suite verhuisde na drie minuten naar de achtergrond, ook met een timeout van 600000 in de voorgrond. Daarna startte ik een tweede wachtopdracht die ik weer moest stoppen. De route uit het issue kon niet: de images van WordPress en MariaDB staan niet lokaal en `start.sh` haalt de plugin van wordpress.org.

## Wat deed je zelf goed

Elke mutant draaide op de tests die hem moeten vangen. Zo bleek dat de test voor "Big Rivers presents: …" niets toetst: de nepbron in de test zoekt met alle woorden tegelijk en geeft het concert nooit terug, dus zonder filter blijft de test groen. Ook de compose-notatie `${BRON_TITELS-…}` heb ik met `docker compose config` nagegaan voor niet gezet, leeg en een waarde met puntkomma.

## Wat heb je onderweg verbeterd

Mijn mutantplugin vervangt hele functies uit een kopie. Bij `lees` gaf dat een vals signaal in de test met `MAX_PAGINAS`, omdat de monkeypatch dan de oude module raakt. Ik heb die meldingen als artefact benoemd en niet als vondst geteld.

## Wat kan structureel beter in de opdracht of de afspraken

- Zet in de opdracht: "Voegt een wijziging een aanroep naar een bron toe, laat de bouwer dan `tests/proxy/nepbron.py` en de testbron in `tests/` dezelfde vraag laten beantwoorden, en de reviewer de nepbron lokaal op 127.0.0.1 draaien tegen de nieuwe code."
- Zet in de opdracht: "Een nepbron die een filter moet aantonen, geeft het af te wijzen geval ook echt terug; de reviewer muteert het filter naar `if True:`."
- Zet in de opdracht: "Vraagt de route `testopstelling/wordpress/`, zeg dan of de images en de plugin lokaal staan of dat ophalen mag; anders vervalt de route vooraf."
