# ADR-005 Tokens voor de API

**Status:** Vastgesteld, 2026-12-28
**Datum:** 2026-12-23
**Versie:** v1.4.0
**Bron:** afgeleid van botenloodsbeheer ADR-005 v1.7.1; besluiten van de stakeholder van 2026-12-23

## Context

De API `/api/v1` bestaat alleen voor de integratiecontainers (ADR-012, ADR-017). De stakeholder besloot: alleen robottokens, geen persoonlijke tokens. Een tweede koppeling, zoals e-boekhouden, krijgt later een eigen token.

## Besluit

**Vorm en opslag.** Een token is `djp_` gevolgd door een prefix van 8 tekens en een geheim van 32 bytes uit `secrets`, in base32. De database bewaart de prefix en een SHA-256-hash van het hele token. Een trage hash is niet nodig: het geheim heeft 256 bits entropie. De waarde verschijnt één keer, vergelijken gebeurt met `hmac.compare_digest`.

**Rechten.** Een vaste lijst in code; een token heeft er minstens één.

| Recht | Voor |
|-------|------|
| `site:importeren` | Leesverzoek opvragen, activiteiten van de site doorgeven, storing melden |
| `concepten:verwerken` | Klaarstaande concepten opvragen en het resultaat melden |
| `vakanties:importeren` | Schoolvakanties doorgeven, storing melden (ADR-017) |
| `evenementen:importeren` | Evenementen in de stad doorgeven, storing melden (ADR-017) |

**Geldigheid en whitelist.** `verloopt_op` is verplicht en ligt hooguit 3 jaar na aanmaken; standaard 365 dagen. De IP-whitelist is verplicht, in CIDR, opgeslagen als `cidr[]`, standaard `KOPPELNET`. Een reeks breder dan /8 (IPv4) of /32 (IPv6) wordt geweigerd, net als een IPv6-reeks die `::ffff:0:0/96` overlapt, omdat die IPv4-adressen in IPv6-vorm dekt. Het clientadres komt van Traefik; Flask vertrouwt via `ProxyFix` precies één proxy (`PROXY_HOPS=1`).

**Maken en intrekken.** Alleen met de CLI in `web`: `flask token robot <naam> --recht ... [--whitelist CIDR] [--dagen N]` en `flask token intrekken <naam>`. Een beheerder ziet de tokens op `/tokens` (naam, rechten, whitelist, vervaldatum, laatst gebruikt, nooit waarde of hash) en kan daar intrekken, met recente inlog (ADR-001). Naam, rechten en whitelist zijn niet te wijzigen; vervangen is een nieuw token maken en het oude intrekken.

**Controle per aanroep.** In deze volgorde: kop `X-Planner-Proxy` geldig (ADR-013), token bestaat en hash klopt, niet verlopen of ingetrokken, IP in de whitelist, recht voor dit endpoint. Een weigering geeft 401 of 403 zonder de reden te verraden, en een logregel `api.geweigerd` met tokennaam en reden. 403 is alleen voor een ontbrekend recht; onbekend, verlopen, ingetrokken en een adres buiten de whitelist geven allemaal dezelfde 401, zodat een gestolen token op een verkeerd adres zich niet als geldig verraadt. Een aanroep zonder bruikbaar token (kop ontbreekt, leeg of onbekend) staat in het log als `onbekend token`, zonder waarde. Een geslaagde aanroep geeft geen logregel en werkt alleen `laatst_gebruikt_op` bij.

**Rate limiting.** In Traefik: 60 aanroepen per minuut per token met een burst van 10, en 300 per minuut per IP-adres (ADR-013).

## Alternatieven

| Optie | Waarom niet |
|-------|-------------|
| Persoonlijke tokens | Besluit van de stakeholder: niet nodig in v1 |
| JWT | Intrekken vraagt toch een lijst in de database |
| OAuth2 client credentials | Een autorisatieserver voor één koppeling |
| Tokens maken in het scherm | Elk token hoort bij een container op de server; wie hem maakt, heeft servertoegang |

## Gevolgen

- Een gelekte database geeft geen bruikbare tokens.
- De statuspagina waarschuwt 31 dagen voor het verlopen (ADR-010).
- Een verkeerde `PROXY_HOPS` maakt de whitelist zinloos; de review van de installatie controleert hem.
- Het prefix `djp_` botst niet met andere tokens op dezelfde server, zodat een gelekt token in een log herkenbaar is.

## Wijzigingslog

| Versie | Datum | Wijziging |
|--------|-------|-----------|
| v1.0.0 | 2026-12-23 | Eerste versie |
| v1.1.0 | 2026-12-23 | Rechten voor de externe kalenderbronnen (ADR-017) |
| v1.2.0 | 2026-12-28 | Vastgesteld door de stakeholder, ongewijzigd (milestone 3, V2) |
| v1.3.0 | 2026-12-28 | Aanvulling: whitelist weigert IPv4-adressen in IPv6-vorm (review aegis op M3-01, #89); verduidelijking, geen nieuw besluit |
| v1.4.0 | 2026-12-28 | Aanvulling: 401 voor alles behalve een ontbrekend recht, en de naam `onbekend token` in het log (M3-02, #90); verduidelijking van 401 of 403, ter bevestiging door de stakeholder |
