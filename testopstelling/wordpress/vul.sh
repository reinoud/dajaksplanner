#!/bin/sh
# Richt WordPress in met The Events Calendar en verzonnen evenementen. Draait in de container cli (wp-cli).
set -eu
for _ in $(seq 60); do  # het WordPress-image zet de bestanden en wp-config.php neer bij de eerste start
  [ -f /var/www/html/wp-config.php ] && wp db check >/dev/null 2>&1 && break
  sleep 1
done
if ! wp core is-installed 2>/dev/null; then
  wp core install --url="$TESTWP_URL" --title="Testopstelling planner" --admin_user=beheer \
    --admin_password="$TESTWP_BEHEER_WACHTWOORD" --admin_email=beheer@example.invalid --skip-email
fi
wp option update timezone_string Europe/Amsterdam >/dev/null
wp rewrite structure '/%postname%/' >/dev/null  # /wp-json/ vraagt mooie permalinks
if [ "$(wp plugin list --name=the-events-calendar --field=version --skip-plugins 2>/dev/null || true)" != "$TEC_VERSIE" ]; then
  wp plugin install the-events-calendar --version="$TEC_VERSIE" --force
fi
wp plugin verify-checksums the-events-calendar  # dezelfde bestanden als op wordpress.org
wp plugin activate the-events-calendar
# Applicatiewachtwoorden vragen https, behalve in een lokale omgeving (alleen 127.0.0.1)
wp config set WP_ENVIRONMENT_TYPE local --type=constant >/dev/null
# Accounts voor de proeven van ADR-012: het robotaccount van de container (Medewerker) en een redacteur (P4).
# Het applicatiewachtwoord maakt proef.py zelf aan en ruimt het op.
for gebruiker in planner-test:contributor redacteur-test:editor; do
  wp user get "${gebruiker%%:*}" >/dev/null 2>&1 ||
    wp user create "${gebruiker%%:*}" "${gebruiker%%:*}@example.invalid" --role="${gebruiker##*:}" --porcelain >/dev/null
done
wp eval-file /vul/evenementen.php
wp eval-file /vul/keuzes.php
wp eval-file /vul/planner.php
