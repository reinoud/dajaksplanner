# De worker

De container `worker` voert dagelijks de opschoning en de taak `ideeen` uit. Hij verwijdert logregels en runs ouder dan 5 jaar en gebruikte inlog-challenges ouder dan 5 minuten, en legt de aantallen vast in een logregel `opschoning.uitgevoerd`.

## De taak `ideeen`

Na de opschoning draait `ideeen`, op dezelfde dag en met dezelfde regels bij een mislukte run. Nu vult ze alleen `feestdag` aan: de feestdagen van dit jaar tot 18 maanden vooruit die nog ontbreken. Een feestdag die een bewerker wijzigde of verwijderde, blijft ongemoeid. `taakrun.aantallen` bevat `{"feestdagen": n}`; bij n boven 0 komt één logregel `feestdag.aangevuld`. Op een nieuwe installatie is de tabel leeg tot de eerste run na `OPSCHOON_TIJDSTIP`; er is geen commando om haar met de hand te starten.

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
