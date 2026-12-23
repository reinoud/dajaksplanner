# Installatie en beheer

Deze handleiding is voor wie de planner op een server installeert en bijwerkt. Ze groeit mee met de applicatie. De stappen voor installeren, bijwerken, de integratiecontainers en back-ups komen erbij zodra die onderdelen gebouwd zijn.

## Wat de server al moet hebben

De planner draait achter een gedeelde Traefik, naast andere applicaties op dezelfde server (ADR-013).

- Twee interne netwerken, eenmalig aangemaakt: `docker network create --internal dajaks_planner_voorkant` en `docker network create --internal --subnet 10.207.0.0/24 dajaks_planner_koppeling`. Voeg ze toe aan het netwerkbestand van de server. Traefik is op beide aangesloten, met alias `traefik` op `dajaks_planner_koppeling`.
- In `.env` staan `INSTALLATIE=dajaks_planner` en `KOPPELNET=10.207.0.0/24`. Het subnet mag niet botsen met andere netwerken op de server.
- De TLS-optie `modern@file` bestaat in de file provider van Traefik en is gelijk aan de optie `default`. Anders geeft een hergebruikte verbinding tussen sites op hetzelfde domein een 421.
- Het entrypoint `intern` (poort 8081, niet gepubliceerd) bestaat. De integratiecontainers bereiken de API alleen daarlangs.
