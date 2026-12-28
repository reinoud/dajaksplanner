#!/usr/bin/env bash
# Proeven van ADR-013 die web en api raken, via een losse Traefik (M2-11, #11; de API: M3-02, #90). Draai na elke wijziging aan
# de labels van web in docker-compose.yml, aan het toegangslog of aan de Traefik-versie:
#   tests/proxy/draai.sh
# Start db, migrate, web en api uit docker-compose.yml met tests/proxy/compose.proef.yml (een losse
# Traefik op dezelfde versie en digest als compose.dev.yml; zie installatie.md voor de gedeelde Traefik). Upstream is de
# echte web en api. Clients draaien in containers met een vast adres.
#
# Draait niet in de standaard pytest-run: het vraagt Docker en duurt een paar minuten.
# Eigen compose-project planner-proxy, INSTALLATIE=proxytest, eigen netwerken op 10.214.60-62.0/24 en
# een eigen imagetag dajaks-planner-proxytest; geen poorten op de host. De dev-stack blijft
# ongemoeid. Ruimt containers, volume en netwerken altijd op. Het script draait niet twee keer tegelijk.
# De verwachte uitkomsten zijn die van Traefik v3.8.1; ze golden ook voor v3.7.20.
set -euo pipefail
cd "$(dirname "$0")/../.."
start=$SECONDS

# Dummywaarden; --env-file /dev/null houdt .env buiten de proef.
unset VERSIE
export INSTALLATIE=proxytest DOMEIN=proxytest.invalid BASIS_URL=https://proxytest.invalid \
  APP_OMGEVING=productie TRAEFIK_CERTRESOLVER=proef \
  DB_SUPERUSER_WACHTWOORD=proef POSTGRES_PASSWORD=proef DB_WEB_WACHTWOORD=proef DB_TAKEN_WACHTWOORD=proef \
  DB_API_WACHTWOORD=proef API_PROXY_GEHEIM=proef-proxygeheim-proef-proxygeheim \
  KOPPELNET=10.214.62.0/24 PROEF_TRAEFIK_KOPPELING=10.214.62.2 \
  SECRET_KEY=proef-proef-proef-proef-proef-proef \
  TOTP_SLEUTEL=AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA= \
  PROEF_TRAEFIK_KLANT=10.214.61.2
klant_adres=10.214.61.10
koppel_adres=10.214.62.10  # een integratiecontainer: staat in KOPPELNET
tlsclient=10.214.61.50
beeld=dajaks-planner-proxytest

c=(docker compose -p planner-proxy --env-file /dev/null -f docker-compose.yml -f tests/proxy/compose.proef.yml)
netwerken=("$INSTALLATIE"_voorkant "$INSTALLATIE"_klant "$INSTALLATIE"_koppeling)
stack_weg() {
  "${c[@]}" down -v --remove-orphans >/dev/null 2>&1 || true
  docker network rm "${netwerken[@]}" >/dev/null 2>&1 || true
}
stack_weg  # resten van een afgebroken run
fout=$(mktemp)
trap 'stack_weg; rm -f "$fout"' EXIT

fouten=()
controle() {  # controle <naam> <commando...>; telt een fout en gaat door
  echo "== $1"
  "${@:2}" || { echo "MISLUKT: $1"; fouten+=("$1"); }
}

klant() {  # klant <argumenten van klant.py...>; KOP en SCHEMA uit de omgeving
  docker run --rm --network "$INSTALLATIE"_klant --ip "$klant_adres" \
    -e DOEL="$PROEF_TRAEFIK_KLANT:8443" -e SCHEMA="${SCHEMA:-https}" -e DOMEIN -e KOP -e TOKEN \
    -e PROXY="$PROEF_TRAEFIK_KLANT:8080" \
    -v "$PWD/tests/proxy:/proef:ro" --entrypoint python "$beeld" -I /proef/klant.py "$@"
}
intern() {  # intern <argumenten van klant.py...>: een integratiecontainer op koppeling, naar het entrypoint intern
  docker run --rm --network "$INSTALLATIE"_koppeling --ip "$koppel_adres" \
    -e DOEL="$PROEF_TRAEFIK_KOPPELING:8081" -e SCHEMA=http -e DOMEIN -e KOP -e TOKEN \
    -v "$PWD/tests/proxy:/proef:ro" --entrypoint python "$beeld" -I /proef/klant.py "$@"
}
traefik_nieuw() {  # een nieuwe Traefik: elke teller van de rem begint leeg
  "${c[@]}" up -d --no-build --no-deps --force-recreate traefik >/dev/null 2>"$fout" \
    || { cat "$fout" >&2; exit 1; }
  klant wacht
}
logs() { "${c[@]}" logs --no-log-prefix "$1" 2>&1; }

# Verplichte waarden ontbreken: compose start niet (een fouttak van de productie-opbouw).
config_verplicht() {
  local naam
  for naam in DOMEIN BASIS_URL TRAEFIK_CERTRESOLVER SECRET_KEY TOTP_SLEUTEL DB_SUPERUSER_WACHTWOORD \
    POSTGRES_PASSWORD DB_WEB_WACHTWOORD DB_TAKEN_WACHTWOORD DB_API_WACHTWOORD API_PROXY_GEHEIM; do
    if env -u "$naam" "${c[@]}" config -q 2>/dev/null; then
      echo "FOUT compose start zonder $naam"; return 1
    fi
  done
  echo "OK  compose start niet zonder een van de verplichte waarden"
}
controle "compose zonder verplichte waarden" config_verplicht

# Elke router op websecure verwijst naar de TLS-optie modern@file; een router zonder verwijzing valt
# terug op de standaardopties van Traefik.
config_tls() {
  local t
  t=$("${c[@]}" config | grep -E 'traefik\.http\.routers\.[a-z-]+\.(entrypoints: websecure|tls\.options: )' \
    | sed -E 's/.*routers\.([a-z-]+)\.(entrypoints|tls\.options): (.*)/\1 \2 \3/' | sort -u)
  [[ -n $t ]] || { echo "FOUT geen router op websecure gevonden"; return 1; }
  diff <(grep ' entrypoints websecure' <<<"$t" | cut -d' ' -f1) \
       <(grep ' tls.options modern@file' <<<"$t" | cut -d' ' -f1) \
    || { echo "FOUT een router op websecure mist tls.options=modern@file (links: mist)"; return 1; }
  echo "OK  elke router op websecure heeft tls.options=modern@file: $(grep -c ' tls.options modern@file' <<<"$t") routers"
}
controle "elke router op websecure verwijst naar modern@file" config_tls

docker network create --internal --subnet 10.214.60.0/24 "$INSTALLATIE"_voorkant >/dev/null
docker network create --internal --subnet 10.214.61.0/24 "$INSTALLATIE"_klant >/dev/null
docker network create --internal --subnet 10.214.62.0/24 "$INSTALLATIE"_koppeling >/dev/null

echo "== image bouwen als $beeld en stack starten"
"${c[@]}" build web >/dev/null 2>"$fout" || { cat "$fout" >&2; exit 1; }
"${c[@]}" up -d --wait --no-build --quiet-pull db migrate web api traefik 2>"$fout" \
  || { cat "$fout" >&2; exit 1; }
controle "web bereikbaar via Traefik" klant wacht

# TLS-handshake op websecure met openssl 3.5; de uitvoer van s_client is het bewijs. De tag van het
# image ververst Dependabot niet (pin buiten de ecosystemen, zie documentatie/beheer/bijwerken.md).
openssl_image=alpine/openssl@sha256:b5d60ce9b9a318fa4efda9b0cd2111fa1e536342072885e8e2ce37c40f653ed9
tls_client() {  # tls_client <argumenten van s_client...>; zonder stdin, dus de handshake alleen
  docker run --rm --network "$INSTALLATIE"_klant --ip "$tlsclient" --entrypoint sh "$openssl_image" \
    -c 'a=$1; n=$2; shift 2; openssl s_client -connect "$a" -servername "$n" "$@" </dev/null 2>&1' _ \
    "$PROEF_TRAEFIK_KLANT:8443" "$DOMEIN" "$@" || true
}
tls_groep() {  # tls_groep <groep in uitvoer> <argumenten...>: TLS 1.3 met precies deze groep
  local uit; uit=$(tls_client "${@:2}"); echo "$uit" | grep -E '^Protocol:|Negotiated TLS1.3 group|Peer Temp Key'
  grep -q "^Protocol: TLSv1.3" <<<"$uit" && grep -Eq "(Negotiated TLS1.3 group|Peer Temp Key): $1(,|\$)" <<<"$uit"
}
tls_geweigerd() {  # tls_geweigerd <argumenten...>: geen TLS-sessie
  local uit; uit=$(tls_client "$@"); echo "$uit" | grep -E 'alert|error|Cipher is' | head -3
  grep -q 'alert protocol version' <<<"$uit" && grep -q 'Cipher is (NONE)' <<<"$uit"
}
controle "TLS 1.3: client met ML-KEM kiest X25519MLKEM768" tls_groep X25519MLKEM768 -tls1_3 -groups X25519MLKEM768:X25519
controle "TLS 1.3: client zonder ML-KEM valt terug op X25519" tls_groep X25519 -tls1_3 -groups X25519
controle "TLS 1.2: geweigerd met alert protocol version" tls_geweigerd -tls1_2

controle "poort 80 verwijst door naar https (301 of 308)" klant http

controle "koppen op /inloggen (200)" klant koppen /inloggen
controle "koppen op een 404 van de applicatie" klant koppen /bestaat-niet
controle "/api/v1/ik: de publieke kant kent /api/ niet (404 van Traefik)" klant pad GET /api/v1/ik 404 traefik
controle "POST /api/v1/ik: ook 404 van Traefik" klant pad POST /api/v1/ik 404 traefik

# Gecodeerde paden: Traefik routeert op het pad zoals het binnenkomt, de applicatie weigert met 400.
for p in /%2Finloggen /%2finloggen/code /%2Fuitnodiging/abc /%5Cinloggen /%00inloggen /%252Finloggen; do
  controle "GET $p: 400 van de applicatie" klant pad GET "$p" 400 app
done
controle "POST /%2Finloggen: 400 van de applicatie, geen rem" klant pad POST /%2Finloggen 400 app
controle "procentcodering in de querystring mag" klant pad GET '/inloggen?volgende=%2Fplanning' 200 app

controle "1 MB op web: 0,9 MB door, 1,1 MB krijgt 413 van Traefik" klant groot
controle "/health/* zonder rem: 100 aanroepen zonder 429" klant health

# De API (M3-02, #90). Eerst twee tokens met een whitelist van één adres: dat van de client op koppeling, en
# een ander adres. De waarde komt alleen in variabelen en in de omgeving van de client, nooit op het scherm.
maak_token() {  # maak_token <naam> <whitelist>; schrijft alleen de waarde naar stdout
  "${c[@]}" exec -T web flask token robot "$1" --recht site:importeren --whitelist "$2" 2>"$fout" \
    | grep -o 'djp_[A-Z2-7]\{60\}' | head -1 || true
}
token=$(maak_token proef-token "$koppel_adres/32")
ander=$(maak_token proef-ander-adres 10.214.62.77/32)
[[ -n $token && -n $ander ]] || { echo "FOUT tokens maken mislukt"; cat "$fout" >&2; exit 1; }
traefik_nieuw >/dev/null
controle "api bereikbaar via intern" intern api_wacht
# Criterium 1 en 3b: een geldig token via intern; een meegestuurde X-Planner-Proxy en X-Forwarded-For veranderen niets.
TOKEN=$token controle "GET /api/v1/ik via intern: 200 met naam, rechten en verloopt_op" intern ik proef-token
TOKEN=$token KOP='X-Planner-Proxy: vervalst' controle "een meegestuurde X-Planner-Proxy wordt door Traefik overschreven (200)" intern pad GET /api/v1/ik 200 app
TOKEN=$token KOP='X-Forwarded-For: 10.99.99.99' controle "een vervalst X-Forwarded-For telt niet: het eigen adres staat in de whitelist (200)" intern pad GET /api/v1/ik 200 app
TOKEN=$ander KOP='X-Forwarded-For: 10.214.62.77' controle "een vervalst X-Forwarded-For maakt een token met een ander adres niet geldig (401)" intern pad GET /api/v1/ik 401 app
# Criterium 2: weigeringen zonder reden (de logregel met naam en reden toetst pytest).
controle "zonder token: 401 van de applicatie" intern pad GET /api/v1/ik 401 app
TOKEN=djp_AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA controle "onbekend token: 401 van de applicatie" intern pad GET /api/v1/ik 401 app
# Criterium 4: de publieke router kent /api/ niet, ook niet met een geldig token.
TOKEN=$token controle "https://DOMEIN/api/v1/ik met een geldig token: 404 van Traefik" klant pad GET /api/v1/ik 404 traefik
# Het entrypoint intern is alleen voor KOPPELNET: vanaf klant (een ander netwerk) 404 van Traefik.
intern_elders() {
  docker run --rm --network "$INSTALLATIE"_klant --ip "$klant_adres" \
    -e DOEL="$PROEF_TRAEFIK_KLANT:8081" -e SCHEMA=http -e DOMEIN -e TOKEN \
    -v "$PWD/tests/proxy:/proef:ro" --entrypoint python "$beeld" -I /proef/klant.py pad GET /api/v1/ik 404 traefik
}
TOKEN=$token controle "intern vanaf een ander netwerk dan koppeling: 404 van Traefik" intern_elders
# Criterium 5, grootte: 2,1 MB geeft 413 als JSON van de applicatie, 3,5 MB een 413 van Traefik.
TOKEN=$token controle "2,1 MB op api: 413 als JSON; 3,5 MB: 413 van Traefik" intern api_groot
# Criterium 3: zonder geldige X-Planner-Proxy is alleen /health/ bereikbaar. web staat met api op voorkant en
# achterkant, dus api:8000 is bereikbaar zonder Traefik; de applicatie weigert.
rechtstreeks() {
  "${c[@]}" exec -T web python -I -c '
import urllib.request as u, urllib.error as e
def s(p):
    try:
        return u.urlopen("http://api:8000" + p).status
    except e.HTTPError as x:
        return x.code
uitkomst = (s("/api/v1/ik"), s("/api/v1/bestaat-niet"), s("/health/live"), s("/health/ready"))
print("api:8000 zonder kop (ik, onbekend pad, live, ready):", uitkomst)
raise SystemExit(0 if uitkomst == (404, 404, 200, 200) else 1)'
}
controle "http://api:8000/api/v1/ik zonder X-Planner-Proxy: 404; /health/ blijft bereikbaar" rechtstreeks
# Logs: de waarde van een token staat nergens, en het log van api toont het adres van de client zonder querystring.
TOKEN=$token controle "GET met querystring op /api/v1/ik: 200" intern pad GET '/api/v1/ik?zoek=PROEFZOEK' 200 app
sleep 1
apilog=$(logs api); traefiklog=$(logs traefik); weblog=$(logs web)
log_api() {
  if grep -qF -e "$token" -e "$ander" <<<"$apilog$traefiklog$weblog"; then
    echo "FOUT een tokenwaarde staat in het log van api, Traefik of web"; return 1
  fi
  if grep -qF -e "$API_PROXY_GEHEIM" <<<"$apilog$traefiklog$weblog"; then
    echo "FOUT het proxygeheim staat in het log van api, Traefik of web"; return 1
  fi
  grep -Eq "^$koppel_adres \\[.*\"GET /api/v1/ik\" 200" <<<"$apilog" \
    || { echo "FOUT regel van /api/v1/ik ontbreekt of toont niet het adres $koppel_adres van de client"; return 1; }
  grep -qF -e PROEFZOEK -e '?' <<<"$apilog" && { echo "FOUT het log van api bevat een querystring"; return 1; }
  echo "OK  geen tokenwaarde in de logs; het log van api toont het adres van de client, zonder querystring"
}
controle "logs van api, Traefik en web zonder tokenwaarde" log_api
# Criterium 5, rem: op een verse Traefik is de burst van het token 10; de 11e of 12e aanroep in een seconde is een 429.
traefik_nieuw >/dev/null
controle "api bereikbaar na een nieuwe Traefik" intern api_wacht
TOKEN=$token controle "12 aanroepen in een seconde: 429 met Retry-After van Traefik" intern api_rem

# Rem op inloggen: elk pad op een verse Traefik. De GET's daarna bewijzen dat een GET nooit remt, ook
# als de teller van POST leeg is.
for p in /inloggen /uitnodiging/proef /herstel/proef /inloggen/passkey/opties; do
  traefik_nieuw >/dev/null
  controle "POST $p: 429 vanaf de 21e" klant rem POST "$p" ja
  controle "GET /inloggen direct daarna: geen rem" klant rem GET /inloggen nee
done

# Toegangslog: geen querystring, geen code, het eigen clientadres bij een vervalste X-Forwarded-For; Traefik logt web niet.
traefik_nieuw >/dev/null
KOP='X-Forwarded-For: 203.0.113.99' controle "GET met vervalste X-Forwarded-For" klant pad GET /proef-xff 404 app
controle "GET /inloggen met querystring" klant pad GET '/inloggen?zoek=PROEFZOEK' 200 app
controle "GET /uitnodiging/<code> met querystring" klant pad GET '/uitnodiging/GEHEIMECODE1?x=PROEFZOEK' 200,404 app
controle "GET /herstel/<code>" klant pad GET /herstel/GEHEIMECODE2 404 app
controle "POST /uitnodiging/<code>/passkey/opties" klant pad POST /uitnodiging/GEHEIMECODE3/passkey/opties 200,400,404,415 app
controle "GET /api/v1/ik?q=ZICHTBAAR (geen router: Traefik logt het zelf)" klant pad GET '/api/v1/ik?q=ZICHTBAAR' 404 traefik
sleep 1  # Gunicorn en Traefik schrijven hun logregel net na het antwoord
webslog=$(logs web); traefiklog=$(logs traefik)
log_web() {
  # Het eigen adres van de klant, niet het vervalste (ADR-013): ProxyFix leest het adres dat Traefik zette.
  grep -Eq "^$klant_adres \\[.*\"GET /proef-xff\" 404" <<<"$webslog" \
    || { echo "FOUT regel van /proef-xff ontbreekt of toont niet het adres $klant_adres van de klant"; return 1; }
  grep -q '"GET /uitnodiging/\.\.\." ' <<<"$webslog" || { echo "FOUT regel met /uitnodiging/... ontbreekt"; return 1; }
  grep -q '"GET /herstel/\.\.\." 404' <<<"$webslog" || { echo "FOUT regel met /herstel/... ontbreekt"; return 1; }
  grep -q '"GET /inloggen" 200' <<<"$webslog" || { echo "FOUT regel van /inloggen zonder querystring ontbreekt"; return 1; }
  if grep -Eq 'GEHEIMECODE|PROEFZOEK|zoek=|203\.0\.113\.99|\?' <<<"$webslog"; then
    echo "FOUT het log van web bevat een code, zoekterm, querystring of vervalst adres:"
    grep -E 'GEHEIMECODE|PROEFZOEK|zoek=|203\.0\.113\.99|\?' <<<"$webslog" | head -3; return 1
  fi
  echo "OK  log van web: /inloggen, /uitnodiging/... en /herstel/... zonder querystring; geen code, zoekterm of vervalst adres; eigen clientadres"
}
controle "toegangslog van web" log_web
log_traefik() {
  grep -q '/api/v1/ik' <<<"$traefiklog" || { echo "FOUT positieve controle: Traefik logt /api/v1/ik niet, het toegangslog staat dus niet aan"; return 1; }
  if grep -Eq 'GEHEIMECODE|PROEFZOEK|proef-xff|/inloggen|/uitnodiging|/herstel' <<<"$traefiklog"; then
    echo "FOUT het toegangslog van Traefik bevat een verzoek aan web:"
    grep -E 'GEHEIMECODE|PROEFZOEK|proef-xff|/inloggen|/uitnodiging|/herstel' <<<"$traefiklog" | head -3 | cut -c1-200; return 1
  fi
  echo "OK  Traefik logt /api/v1/ik (geen router) maar geen enkel verzoek aan web"
}
controle "accesslogs=false: Traefik logt geen verzoek aan web" log_traefik

echo "Klaar in $((SECONDS - start)) s."
if ((${#fouten[@]})); then
  printf 'Mislukte controles (%d):\n' "${#fouten[@]}"; printf '  %s\n' "${fouten[@]}"; exit 1
fi
echo "Alle controles geslaagd."
