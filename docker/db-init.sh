#!/bin/sh
# Maakt de databaserollen (ADR-005, ADR-006, ADR-007, ADR-009). Het script draait als de superuser
# `postgres`; die gebruikt alleen dit script. De rollen zelf zijn geen superuser:
#   planner        eigenaar van de database, gebruikt door migrate
#   planner_web    de webapplicatie
#   planner_taken  de worker (mag het log opschonen)
#   planner_api    de container api (ADR-005)
# Het wachtwoord van planner komt uit DB_PLANNER_WACHTWOORD
# (in .env: POSTGRES_PASSWORD).
# Draait vanzelf bij een lege database. Bij een bestaand volume, of om een wachtwoord te
# wijzigen, opnieuw te draaien met:
#   docker compose -f compose.dev.yml up -d db
#   docker compose -f compose.dev.yml exec db sh /docker-entrypoint-initdb.d/rollen.sh
# De rechten op tabellen zet de migratie.
set -eu
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -v planner="$DB_PLANNER_WACHTWOORD" -v web="$DB_WEB_WACHTWOORD" -v taken="$DB_TAKEN_WACHTWOORD" \
  -v api="$DB_API_WACHTWOORD" <<'SQL'
SELECT format('CREATE ROLE %I', rol) FROM unnest(ARRAY['planner', 'planner_web', 'planner_taken', 'planner_api']) AS rol
  WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = rol)\gexec
ALTER ROLE planner LOGIN NOSUPERUSER NOCREATEROLE NOCREATEDB PASSWORD :'planner';
ALTER ROLE planner_web LOGIN PASSWORD :'web';
ALTER ROLE planner_taken LOGIN PASSWORD :'taken';
ALTER ROLE planner_api LOGIN PASSWORD :'api';
SELECT format('ALTER DATABASE %I OWNER TO planner', current_database())\gexec
SQL
