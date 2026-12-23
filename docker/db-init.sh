#!/bin/sh
# Maakt de rollen zonder superuser (ADR-006, ADR-007, ADR-009): planner_web voor de webapplicatie
# en planner_taken voor de worker (mag het log opschonen). planner_api volgt met de API.
# Draait vanzelf bij een lege database. Bij een bestaand volume, of om een wachtwoord te
# wijzigen, opnieuw te draaien met:
#   docker compose -f compose.dev.yml up -d db
#   docker compose -f compose.dev.yml exec db sh /docker-entrypoint-initdb.d/rollen.sh
# De rechten op tabellen zet de migratie.
set -eu
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -v web="$DB_WEB_WACHTWOORD" -v taken="$DB_TAKEN_WACHTWOORD" <<'SQL'
SELECT format('CREATE ROLE %I', rol) FROM unnest(ARRAY['planner_web', 'planner_taken']) AS rol
  WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = rol)\gexec
ALTER ROLE planner_web LOGIN PASSWORD :'web';
ALTER ROLE planner_taken LOGIN PASSWORD :'taken';
SQL
