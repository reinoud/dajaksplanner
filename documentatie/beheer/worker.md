# De worker

De container `worker` voert dagelijks de opschoning en de taak `ideeen` uit. Hij verwijdert logregels en runs ouder dan 5 jaar en gebruikte inlog-challenges ouder dan 5 minuten. Bij elke activiteit waarvan de einddatum meer dan 5 jaar geleden ligt, maakt hij ook wie **Dit jaar niet** koos en de reden leeg (`activiteiten` in de aantallen). Hij legt de aantallen vast in een logregel `opschoning.uitgevoerd`.

## De taak `ideeen`

Na de opschoning draait `ideeen`, op dezelfde dag en met dezelfde regels bij een mislukte run. Ze vult twee dingen aan, in één transactie:

- **Feestdagen** van dit jaar tot 18 maanden vooruit die nog ontbreken. Een feestdag die een bewerker wijzigde of verwijderde, blijft ongemoeid. Bij nieuwe feestdagen komt één logregel `feestdag.aangevuld`.
- **Ideeën** (tabel `activiteit`, status `idee`): voor elke vaste activiteit een idee per datum van vandaag tot 18 maanden vooruit, als dat idee er nog niet is. De unieke sleutel (vaste activiteit, jaar, volgnummer) voorkomt dubbele ideeën, ook als twee runs of de worker en een opslag in `web` elkaar kruisen. De worker voegt alleen toe: een idee dat een bewerker wijzigde, een activiteit vanaf klaar en een idee uit het verleden blijven ongemoeid. Overslaan gebruikt de vakanties (behalve die met herkomst `verwijderd`) en de lange weekenden van de geraakte jaren. Bij nieuwe ideeën komt één logregel `idee.aangevuld` met `{"toegevoegd": n}`.

`taakrun.aantallen` bevat `{"feestdagen": n, "ideeen": m}`. Een run zonder nieuws schrijft geen logregel.

De worker leest `vaste_activiteit`, `vaste_activiteit_datum` en `vakantie` en schrijft alleen `activiteit` (INSERT; migratie 0009). Wijzigt een bewerker een vaste activiteit, dan rekent `web` de ideeën vanaf vandaag direct opnieuw uit; de worker is daarvoor niet nodig. Wijzig je een vakantie, dan verschuift een bestaand idee niet vanzelf: sla de vaste activiteit opnieuw op, zonder iets te wijzigen, om de ideeën opnieuw te laten uitrekenen. Een vaste activiteit die je net hebt toegevoegd, krijgt haar ideeën direct; de worker vult ze elke nacht verder aan als het venster van 18 maanden opschuift. Op een nieuwe installatie is de tabel leeg tot de eerste run na `OPSCHOON_TIJDSTIP`; er is geen commando om haar met de hand te starten.

## Instellingen

| Variabele | Standaard | Betekenis |
|-----------|-----------|-----------|
| `OPSCHOON_TIJDSTIP` | `04:00` | Tijd (`HH:MM`) waarna de opschoning draait, als ze vandaag nog niet draaide |
| `TZ` | `Europe/Amsterdam` | Tijdzone van dat tijdstip |

Een ongeldige waarde stopt de worker bij het starten, met een melding die de variabele noemt. `TZ` geldt ook voor de tijden in het technische log; een ongeldige `TZ` stopt daarom ook `web`. Een gemiste dag wordt niet ingehaald.

## Healthcheck

`flask taken gezond` geeft afsluitcode 0 als de hartslag in de tabel `taakrun` (rij met `taak` = `hartslag`) jonger is dan 2 minuten. Docker draait dit commando als healthcheck.

## Een run nalopen

Elke run staat in `taakrun` met status `bezig`, `geslaagd` of `mislukt`, de aantallen en bij een fout een vaste omschrijving. De foutklasse staat in het containerlog (`docker compose logs worker`). Een mislukte run telt als run van die dag; de opschoning probeert pas de volgende dag opnieuw.

Twee workers tegelijk zijn veilig: een advisory lock laat één run per taak toe.
