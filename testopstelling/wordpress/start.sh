#!/usr/bin/env bash
# Start de testopstelling en richt hem in: ./start.sh. Opnieuw draaien kan; wat er al is, blijft.
# Weggooien: docker compose -f testopstelling/wordpress/compose.yml down -v
set -euo pipefail
cd "$(dirname "$0")"
docker compose up -d --wait db wordpress
docker compose run --rm cli sh /vul/vul.sh
echo "Klaar: http://127.0.0.1:${TESTWP_POORT:-8090}/wp-json/tribe/events/v1/events"
