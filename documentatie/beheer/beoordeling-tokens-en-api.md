# Beoordeling van robottokens en de API

**Versie:** v0.1.0 · **Datum:** 2026-12-28 · **Issue:** #97 (M3-10)

Loop deze route zelf na op de dev-stack, vóór de uitrol van de API (#98). Ze toetst robottokens (ADR-005) en de API achter het entrypoint `intern` van Traefik (ADR-013): maken, tonen en intrekken, de controle per aanroep, de import van vakanties en evenementen, en wat `/status` daarvan laat zien. De uitleg staat in `tokens.md` en `integratiecontainers.md`.

## Voorbereiding

1. Controleer dat `.env` de sleutels `DB_API_WACHTWOORD` en `API_PROXY_GEHEIM` heeft: `cut -d= -f1 .env`. Ontbreken ze, maak ze dan met `openssl rand -hex 32` (het proxygeheim moet minstens 32 tekens zijn) en draai `rollen.sh` zoals in `lokaal-starten.md` onder "Rollen in een bestaand volume".
2. Start de stack: `docker compose -f compose.dev.yml up --build -d`. `docker compose -f compose.dev.yml ps` toont `api` als `healthy`.
3. Bram (beheerder), Wies (bewerker) en Kees (kijker) moeten kunnen inloggen, elk in een eigen browser of profiel. Zijn ze er nog niet, maak ze dan met `flask gebruiker seed` (zie `lokaal-starten.md`).
4. Open een terminal in de werkmap en zet deze hulpfuncties klaar. `api` roept aan vanuit een wegwerpcontainer op het netwerk `koppeling`, zoals een integratiecontainer; vanaf de host is `intern` niet bereikbaar. Heeft `.env` een andere `INSTALLATIE` of `KOPPELNET`, pas dan de netwerknaam en de adressen aan.

```
dc() { docker compose -f compose.dev.yml "$@"; }
maak() { dc exec -T web flask token robot "$@" | tail -n 1; }
api() { docker run --rm -i --network dajaks_planner_koppeling --ip "${IP:-10.207.0.50}" curlimages/curl:8.11.1 -s -w ' %{http_code}\n' -H "Authorization: Bearer $TOKEN" "$@"; }
U=http://traefik:8081/api/v1
```

`maak` zet de waarde van een token in een shellvariabele, zodat hij niet op het scherm of in de geschiedenis komt. Een tokennaam is na deze route bezet, ook na intrekken. Loop je de route een tweede keer, gebruik dan namen als `proef2-vakanties`.

Vink het vakje af of schrijf op wat je zag. Meldingen staan tussen aanhalingstekens.

## A. Tokens maken met de CLI

| Stap | Handeling | Verwacht | Uitkomst |
|------|-----------|----------|----------|
| A1 | `dc exec web flask token robot proef-zien --recht vakanties:importeren` | "De waarde staat nergens anders. Zet hem nu in het geheim van de container:" met daaronder `djp_` en 60 tekens. Er is geen opdracht die de waarde opnieuw toont. | [ ] |
| A2 | Dezelfde opdracht met `proef-x --recht wijzigen:alles` | "Error: Onbekend recht: wijzigen:alles. Kies uit site:importeren, concepten:verwerken, vakanties:importeren, evenementen:importeren." | [ ] |
| A3 | Met `proef-x --recht vakanties:importeren --dagen 1096` | "Error: --dagen is een getal van 1 tot en met 1095 (3 jaar)." | [ ] |
| A4 | Met `proef-x --recht vakanties:importeren --whitelist 0.0.0.0/0`, daarna met `--whitelist 10.207.0.5/24` | "Error: De reeks 0.0.0.0/0 is te breed. Hij mag hooguit /8 (IPv4) of /32 (IPv6) zijn." en "Error: '10.207.0.5/24' is geen geldige reeks. ..." | [ ] |
| A5 | Met `Proef-Zien --recht vakanties:importeren` | "Error: Er is al een token met deze naam, ook een ingetrokken. Kies een andere naam." | [ ] |
| A6 | Maak de tokens voor de rest van de route (blok hieronder). | Elke variabele begint met `djp_` (`echo ${#VAK}` geeft 64); `UPDATE 1` en "Het token proef-ingetrokken is ingetrokken." | [ ] |

```
VAK=$(maak proef-vakanties --recht vakanties:importeren)
EVE=$(maak proef-evenementen --recht evenementen:importeren)
ADRES=$(maak proef-adres --recht vakanties:importeren --whitelist 10.207.0.99/32)
VER=$(maak proef-verlopen --recht vakanties:importeren --dagen 1)
ING=$(maak proef-ingetrokken --recht vakanties:importeren)
KORT=$(maak proef-kort --recht vakanties:importeren --dagen 20)
dc exec -T db psql -U planner -d planner -c "UPDATE robottoken SET aangemaakt_op = now() - interval '2 days', verloopt_op = now() - interval '1 minute' WHERE naam = 'proef-verlopen'"
dc exec web flask token intrekken proef-ingetrokken
```

De `UPDATE` laat `proef-verlopen` direct verlopen; een token van minder dan een dag kan de CLI niet maken. Hij zet ook `aangemaakt_op` terug, omdat de tabel een vervaldatum vóór het aanmaken weigert.

## B. Het scherm Tokens en de status

| Stap | Handeling | Verwacht | Uitkomst |
|------|-----------|----------|----------|
| B1 | Bram opent **Tokens**. Zoek met de paginabron (Cmd+U) naar `djp_`. | Per token naam, rechten, whitelist, verloopt op, laatst gebruikt ("Nog niet gebruikt") en status: **Actief**, **Verlopen** bij `proef-verlopen`, **Ingetrokken op** met het moment bij `proef-ingetrokken`. `djp_` en een hash van 64 tekens staan nergens. | [ ] |
| B2 | Wies en Kees openen `/tokens` en `/status`. | "Je hebt hier geen rechten voor." | [ ] |
| B3 | Bram kiest bij `proef-zien` **Intrekken** en de knop "proef-zien intrekken", binnen 10 minuten na zijn inlog. | "Het token proef-zien is ingetrokken." Status **Ingetrokken op**. Bij **Log**: `token.ingetrokken` met Bram als actor. | [ ] |
| B4 | Doe eerst C en D. Is Bram's inlog dan ouder dan 10 minuten, trek dan `proef-adres` in. | Eerst het inlogscherm. Na het inloggen terug op Tokens met "Je bent opnieuw ingelogd. Kies Intrekken nog een keer." `proef-adres` is nog **Actief**; een tweede keer Intrekken lukt. | [ ] |
| B5 | Bram opent **Status**. | Onder **Robottokens** de tokens die niet zijn ingetrokken. Waarschuwingen "Het robottoken proef-kort verloopt binnen 31 dagen." en "Het robottoken proef-verlopen is verlopen."; geen waarschuwing voor de ingetrokken tokens en geen waarde. | [ ] |

## C. De API via het entrypoint intern

Elke regel `api ...` eindigt met de status. Een 401 en 403 noemen nooit de reden.

| Stap | Handeling | Verwacht | Uitkomst |
|------|-----------|----------|----------|
| C1 | `TOKEN=$VAK api $U/ik` | `{"rechten":["vakanties:importeren"],"token":"proef-vakanties","verloopt_op":"..."} 200` | [ ] |
| C2 | Onbekend en leeg: `TOKEN=djp_ABCDEFGH$(printf 'A%.0s' {1..52}) api $U/ik` en `TOKEN= api $U/ik` | Twee keer `{"fout":"Unauthorized"} 401` | [ ] |
| C3 | Verlopen en ingetrokken: `TOKEN=$VER api $U/ik` en `TOKEN=$ING api $U/ik` | Twee keer 401 | [ ] |
| C4 | Buiten de whitelist: `TOKEN=$ADRES api $U/ik`. Daarna vanaf het eigen adres: `TOKEN=$ADRES IP=10.207.0.99 api $U/ik` | Eerst 401, vanaf `10.207.0.99` 200 | [ ] |
| C5 | Vervalst adres: `TOKEN=$ADRES api -H 'X-Forwarded-For: 10.207.0.99' $U/ik` | 401: de API gebruikt het adres dat Traefik ziet | [ ] |
| C6 | Recht ontbreekt: `TOKEN=$VAK api -X PUT -H 'Content-Type: application/json' -d '{"evenementen": []}' $U/bronnen/evenementen` | `{"fout":"Forbidden"} 403` | [ ] |
| C7 | Zonder proxykop, rechtstreeks naar `api`: `docker run --rm --network dajaks_planner_voorkant curlimages/curl:8.11.1 -s -w ' %{http_code}\n' -H "Authorization: Bearer $VAK" http://api:8000/api/v1/ik` | `{"fout":"Not Found"} 404` | [ ] |
| C8 | Via de publieke router: `curl -s -w ' %{http_code}\n' -H "Authorization: Bearer $VAK" http://127.0.0.1:8080/api/v1/ik` | `404 page not found 404` (Traefik) | [ ] |
| C9 | Te groot: `head -c 2200000 /dev/zero \| tr '\0' 'a' \| TOKEN=$VAK api -X PUT -H 'Content-Type: application/json' --data-binary @- $U/bronnen/vakanties` | `{"fout":"Request Entity Too Large"} 413`. Herhaal daarna 20 keer, met 1,2 s pauze vanwege de rem: `for i in $(seq 20); do head -c 2200000 /dev/zero \| tr '\0' 'a' \| TOKEN=$VAK api -X PUT -H 'Content-Type: application/json' --data-binary @- $U/bronnen/vakanties; sleep 1.2; done`: steeds 413, nooit 502 | [ ] |
| C10 | Te vaak: `TOKEN=$KORT api -o /dev/null "$U/ik?n=[1-12]"`, direct daarna `TOKEN=$KORT api -D - -o /dev/null $U/ik` | Tien keer 200, dan 429. Het tweede commando toont `HTTP/1.1 429 Too Many Requests` en `Retry-After` | [ ] |
| C11 | Bram opent **Log**. Daarna: `dc logs api web \| grep -c djp_` | Regels `api.geweigerd` met als actor "onbekend token" (C2, zonder verwijzing) of de tokennaam, en reden `onbekend`, `verlopen`, `ingetrokken`, `ip` of `recht`. Geen regel voor C1, C7 en C8. Nergens een waarde: het commando geeft `0` | [ ] |

## D. De import van vakanties en evenementen

Gebruik verzonnen namen en een schooljaar ver vooruit, zodat de proef niet botst met echte vakanties.

| Stap | Handeling | Verwacht | Uitkomst |
|------|-----------|----------|----------|
| D1 | De eerste `PUT` hieronder. | `{"bijgewerkt":0,"nieuw":2,"ongeldig":1,"ontvangen":3,"overgeslagen":0} 200`. "Fout" heeft `van` na `tot` en telt als ongeldig. | [ ] |
| D2 | Dezelfde `PUT` nog een keer. | `"nieuw":0`, `"overgeslagen":2`: een rij zonder verschil wordt niet bijgewerkt. | [ ] |
| D3 | De `PUT` naar `/bronnen/evenementen`. | `"nieuw":1`. Wies ziet "Proeffestival" bij **Evenementen**. | [ ] |
| D4 | Wies opent bij **Vakanties** "Proefvakantie" en zet Van op 13 oktober 2030. | Opgeslagen. | [ ] |
| D5 | De tweede `PUT` hieronder, met andere datums voor beide vakanties. | `"bijgewerkt":1,"overgeslagen":1`. Proefvakantie houdt 13 oktober, de wijziging van Wies; Proefwinter begint nu op 20 december. | [ ] |
| D6 | De `POST` naar `lezen-mislukt` hieronder. Bram opent **Status**. | `{} 201`. De waarschuwing "De laatste lezing van de vakanties is mislukt (site_onbereikbaar)."; bij **Laatste lezing vakanties** de status mislukt met de reden. **Laatste lezing evenementen** toont geslaagd met de aantallen van D3. | [ ] |
| D7 | Fout aangeroepen: `lezen-mislukt` met reden `iets anders`, met reden `site_leeg` naar `/bronnen/uitdordrecht/lezen-mislukt`, en kapotte JSON (`-d '{"schooljaar": '`) naar `/bronnen/vakanties`. | 422, 403 (het token heeft geen recht op evenementen) en 422. | [ ] |

```
TOKEN=$VAK api -X PUT -H 'Content-Type: application/json' -d '{"schooljaar": "2030-2031", "vakanties": [{"naam": "Proefvakantie", "van": "2030-10-12", "tot": "2030-10-20"}, {"naam": "Proefwinter", "van": "2030-12-21", "tot": "2031-01-05"}, {"naam": "Fout", "van": "2031-02-10", "tot": "2031-02-01"}]}' $U/bronnen/vakanties
TOKEN=$EVE api -X PUT -H 'Content-Type: application/json' -d '{"evenementen": [{"bron_id": 9001, "naam": "Proeffestival", "van": "2030-06-07", "tot": "2030-06-08"}]}' $U/bronnen/evenementen
TOKEN=$VAK api -X PUT -H 'Content-Type: application/json' -d '{"schooljaar": "2030-2031", "vakanties": [{"naam": "Proefvakantie", "van": "2030-10-05", "tot": "2030-10-13"}, {"naam": "Proefwinter", "van": "2030-12-20", "tot": "2031-01-05"}]}' $U/bronnen/vakanties
TOKEN=$VAK api -X POST -H 'Content-Type: application/json' -d '{"reden": "site_onbereikbaar"}' $U/bronnen/rijksoverheid/lezen-mislukt
```

## E. De integratiecontainer met een nepbron

Dit blok draait `integratie-rijksoverheid` tegen de nepbron uit `tests/proxy/nepbron.py` in plaats van de rijksoverheid. `--no-deps` laat de rest van de stack ongemoeid. De container leest direct na elke start; `docker restart` laat hem dus opnieuw lezen.

```
mkdir -p secrets && chmod 0700 secrets
printf '%s' "$VAK" > secrets/api_token_rijksoverheid && chmod 0644 secrets/api_token_rijksoverheid
dc --profile integratie build integratie-rijksoverheid
dc --profile integratie run -d --no-deps --name proef-rijksoverheid -e BRON_URL=http://nepbron:8000 integratie-rijksoverheid
```

| Stap | Handeling | Verwacht | Uitkomst |
|------|-----------|----------|----------|
| E1 | Het blok hierboven; na tien seconden `docker logs proef-rijksoverheid`. De nepbron draait nog niet. | "Lezen mislukt: site_onbereikbaar" en "Mislukte lezing gemeld: site_onbereikbaar, status 201". Geen token in het log. | [ ] |
| E2 | `docker run -d --name nepbron --network dajaks_planner_buiten -e GEDRAG=goed -v "$PWD/tests/proxy:/proef:ro" --entrypoint python dajaks-planner-app -I /proef/nepbron.py`, daarna `docker restart proef-rijksoverheid` en het log. | Twee keer "Doorgegeven aan de planner: /bronnen/vakanties, status 200". | [ ] |
| E3 | Wies opent **Vakanties**; Bram opent **Status**. | Proefherfst en Proefkerst in de twee schooljaren vanaf dit jaar. **Laatste lezing vakanties**: geslaagd met de aantallen; de waarschuwing van D6 is weg. | [ ] |
| E4 | `docker rm -f nepbron`, start hem opnieuw met `GEDRAG=omleiding`, herstart de container en lees het log. | "Lezen mislukt: site_geweigerd" en "Mislukte lezing gemeld: site_geweigerd, status 201". Status: "De laatste lezing van de vakanties is mislukt (site_geweigerd)." | [ ] |

## F. Opruimen

| Stap | Handeling | Verwacht | Uitkomst |
|------|-----------|----------|----------|
| F1 | `docker rm -f proef-rijksoverheid nepbron` en `rm secrets/api_token_rijksoverheid` | Container, nepbron en tokenbestand zijn weg. | [ ] |
| F2 | `for n in proef-vakanties proef-evenementen proef-verlopen proef-kort proef-ingetrokken; do dc exec -T web flask token intrekken $n; done` | Per token "Het token ... is ingetrokken."; bij `proef-ingetrokken` "Error: Dit token bestaat niet of is al ingetrokken." | [ ] |
| F3 | Bram opent **Status**; daarna `TOKEN=$VAK api $U/ik`. | Geen waarschuwing over robottokens meer; de aanroep geeft 401. | [ ] |
| F4 | Wies verwijdert de proefvakanties uit D en E en "Proeffestival". Daarna `unset TOKEN VAK EVE ADRES VER ING KORT` en `dc down` (zonder `-v`, dan blijft de database staan). | De vakanties staan niet meer in de lijst. | [ ] |

De tokens blijven als ingetrokken rij in de tabel staan; zo kan hun naam niet opnieuw worden gebruikt (zie `tokens.md`, Bewaren).

## De uitkomst vastleggen

Zet de uitkomst als commentaar in #97: per blok het aantal stappen ok en de nummers van de afwijkingen. Maak per afwijking een eigen issue met label `bug` en één ernstlabel: `ernst:hoog`, `ernst:middel` of `ernst:laag`. Noem de stap en wat je zag, zonder tokens, wachtwoorden of serverpaden. `ernst:hoog` blokkeert M3-11 (#98) tot het is opgelost.

## Wijzigingslog

| Versie | Datum | Wijziging |
|--------|-------|-----------|
| v0.1.0 | 2026-12-28 | Eerste versie, voor #97 (M3-10) |
