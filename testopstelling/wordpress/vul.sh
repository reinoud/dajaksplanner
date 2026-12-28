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
if [ "$(wp plugin get the-events-calendar --field=version 2>/dev/null || true)" != "$TEC_VERSIE" ]; then
  wp plugin install the-events-calendar --version="$TEC_VERSIE" --force
fi
wp plugin verify-checksums the-events-calendar  # dezelfde bestanden als op wordpress.org
wp plugin activate the-events-calendar
wp eval-file /vul/evenementen.php
