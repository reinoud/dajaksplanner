# ADR-011 Bibliotheken

**Status:** Vastgesteld, 2026-12-23
**Datum:** 2026-12-23
**Versie:** v1.1.0
**Bron:** afgeleid van botenloodsbeheer ADR-011 v1.3.1

## Context

De stack is Python, Flask, Gunicorn, PostgreSQL en Traefik. Elke afhankelijkheid is onderhoud en een mogelijk lek in de toeleveringsketen. Een bibliotheek komt er alleen als ze een echt probleem oplost dat niet in een paar regels code past.

## Besluit

| Doel | Keuze |
|------|-------|
| Web en server | Flask, Gunicorn |
| Database | SQLAlchemy 2 met Flask-SQLAlchemy, psycopg 3 met `libpq5` uit Debian |
| Migraties | Alembic, elke migratie met een werkende downgrade |
| Formulieren en CSRF | Flask-WTF |
| Passkeys | `webauthn` |
| Wachtwoordhash | `argon2-cffi` |
| TOTP en QR-code | `pyotp`, segno |
| Versleuteling TOTP-geheim | `cryptography` (Fernet) |
| Planregels, feestdagen, Pasen | Standaardbibliotheek (`datetime`) |
| Integratiecontainer | Alleen de standaardbibliotheek: `urllib.request`, `json`, `html` |
| API-contract | Handgeschreven `openapi.yaml`, getoetst met openapi-spec-validator in de tests |
| Tests, lint, pakketten | pytest, Playwright, ruff, uv met lockbestand |

## Alternatieven

| Afgewezen | Waarom |
|-----------|--------|
| `holidays` of `dateutil` | Elf feestdagen en Pasen zijn een paar regels code |
| `requests` in de integratiecontainer | Een handvol JSON-aanroepen naar WordPress en zes naar de API; de standaardbibliotheek volstaat |
| Pillow, openpyxl, zeep | Geen foto's, geen Excel en geen e-boekhouden in v1 |

## Gevolgen

- Het image op `python:3.14-slim` krijgt alleen `libpq5` als systeembibliotheek.
- Een nieuwe afhankelijkheid vraagt een korte notitie met reden en alternatief.

## Wijzigingslog

| Versie | Datum | Wijziging |
|--------|-------|-----------|
| v1.0.0 | 2026-12-23 | Eerste versie |
| v1.1.0 | 2026-12-23 | Vastgesteld door de stakeholder |
