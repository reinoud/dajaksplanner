#!/usr/bin/env bash
# Proeven van ADR-013 die web en api raken, via een losse Traefik (M2-11, #11; de API: M3-02, #90; de integratiecontainers
# rijksoverheid: M3-03, #91, uitdordrecht: M3-05, #92, en wordpress: M4-03, #161). Draai na elke wijziging aan
# de labels van web in docker-compose.yml, aan het toegangslog of aan de Traefik-versie:
#   tests/proxy/draai.sh
# Start db, migrate, web en api uit docker-compose.yml met tests/proxy/compose.proef.yml (een losse
# Traefik op dezelfde versie en digest als compose.dev.yml; zie installatie.md voor de gedeelde Traefik). Upstream is de
# echte web en api. Clients draaien in containers met een vast adres.
#
# Draait niet in de standaard pytest-run: het vraagt Docker en duurt een paar minuten.
# Eigen compose-project planner-proxy, INSTALLATIE=proxytest, eigen netwerken op 10.214.60-63.0/24 en
# eigen imagetags dajaks-planner-proxytest en dajaks-planner-integratie-proxytest; geen poorten op de host. De dev-stack blijft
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
integratiebeeld=dajaks-planner-integratie-proxytest
integratie=planner-proxy-integratie
nepbron=planner-proxy-nepbron
integratie_adres=10.214.62.20  # staat in KOPPELNET; het token van de proef geldt alleen voor dit adres
nepbron_adres=10.214.63.10
geheimvolume="$INSTALLATIE"_geheim
geheimvolume2="$INSTALLATIE"_geheim2  # een tokenbestand met twee regels
geheimvolume3="$INSTALLATIE"_geheim3  # het token van uitdordrecht
geheimvolume4="$INSTALLATIE"_geheim4  # het token van uitdordrecht, met twee regels
geheimvolume5="$INSTALLATIE"_geheim5  # het token van wordpress; bewust zonder wachtwoordbestand

c=(docker compose -p planner-proxy --env-file /dev/null -f docker-compose.yml -f tests/proxy/compose.proef.yml)
netwerken=("$INSTALLATIE"_voorkant "$INSTALLATIE"_klant "$INSTALLATIE"_koppeling "$INSTALLATIE"_buiten)
stack_weg() {
  docker rm -f "$integratie" "$nepbron" >/dev/null 2>&1 || true
  "${c[@]}" down -v --remove-orphans >/dev/null 2>&1 || true
  docker volume rm "$geheimvolume" "$geheimvolume2" "$geheimvolume3" "$geheimvolume4" "$geheimvolume5" >/dev/null 2>&1 || true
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
# buiten is in productie het uitgaande netwerk van de integratiecontainers; hier alleen voor de nepbron.
docker network create --internal --subnet 10.214.63.0/24 "$INSTALLATIE"_buiten >/dev/null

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
maak_token() {  # maak_token <naam> <whitelist> [recht]; schrijft alleen de waarde naar stdout
  "${c[@]}" exec -T web flask token robot "$1" --recht "${3:-site:importeren}" --whitelist "$2" 2>"$fout" \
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
TOKEN=$token controle "2,1 MB op api, 20 keer achter elkaar: steeds 413 (nooit 502)" intern api_groot20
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
  echo "OK  geen tokenwaarde en geen proxygeheim in de logs; het log van api toont het adres van de client, zonder querystring"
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

# Toegangslog: geen querystring, geen code, het eigen clientadres bij een vervalste X-Forwarded-For; Traefik logt web en api niet.
traefik_nieuw >/dev/null
KOP='X-Forwarded-For: 203.0.113.99' controle "GET met vervalste X-Forwarded-For" klant pad GET /proef-xff 404 app
controle "GET /inloggen met querystring" klant pad GET '/inloggen?zoek=PROEFZOEK' 200 app
controle "GET /uitnodiging/<code> met querystring" klant pad GET '/uitnodiging/GEHEIMECODE1?x=PROEFZOEK' 200,404 app
controle "GET /herstel/<code>" klant pad GET /herstel/GEHEIMECODE2 404 app
controle "POST /uitnodiging/<code>/passkey/opties" klant pad POST /uitnodiging/GEHEIMECODE3/passkey/opties 200,400,404,415 app
controle "GET /api/v1/ik?q=ZICHTBAAR (geen router: Traefik logt het zelf)" klant pad GET '/api/v1/ik?q=ZICHTBAAR' 404 traefik
TOKEN=$token controle "GET /api/v1/ik via intern (de router api logt niet)" intern pad GET /api/v1/ik 200 app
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
  if grep -q -- '-api@docker' <<<"$traefiklog"; then
    echo "FOUT het toegangslog van Traefik bevat een verzoek via de router api:"
    grep -- '-api@docker' <<<"$traefiklog" | head -3 | cut -c1-200; return 1
  fi
  echo "OK  Traefik logt /api/v1/ik (geen router) maar geen enkel verzoek aan web of via de router api"
}
controle "accesslogs=false: Traefik logt geen verzoek aan web of api" log_traefik

# De integratiecontainer rijksoverheid (M3-03, #91, ADR-017, ADR-012): een eigen image zonder root, alleen-lezen en zonder
# omleidingen, die de API via het entrypoint intern aanroept. De nepbron (tests/proxy/nepbron.py) staat op het netwerk
# buiten; de container op koppeling en buiten, zoals in productie. Het token geldt alleen voor het adres van de container
# en staat in een volume (/run/secrets/api_token), niet in de omgeving. In de omgeving staat wel een nepgeheim, dat nergens
# terecht mag komen (criterium 5). De database lees je met psql in de container db (de lokale socket vertrouwt postgres).
echo "== integratie-image bouwen als $integratiebeeld"
docker build -q -f docker/Dockerfile.integratie -t "$integratiebeeld" . >/dev/null 2>"$fout" \
  || { cat "$fout" >&2; exit 1; }
traefik_nieuw >/dev/null
robot=$(maak_token proef-integratie "$integratie_adres/32" vakanties:importeren)
[[ -n $robot ]] || { echo "FOUT token voor de integratiecontainer maken mislukt"; cat "$fout" >&2; exit 1; }
docker volume create "$geheimvolume" >/dev/null
docker run --rm --user root -v "$geheimvolume":/s -e T="$robot" --entrypoint python "$beeld" -I -c \
  'import os; open("/s/api_token", "w").write(os.environ["T"])'
docker volume create "$geheimvolume2" >/dev/null
docker run --rm --user root -v "$geheimvolume2":/s -e T="$robot" --entrypoint python "$beeld" -I -c \
  'import os; open("/s/api_token", "w").write(os.environ["T"] + "\nnog-een-regel\n")'

sql() { "${c[@]}" exec -T db psql -U postgres -d planner -tA -c "$1"; }
# integratie_start <gedrag van de nepbron: goed, omleiding of druppel> [volume met het tokenbestand] [bron] [commando...]
# Zonder commando draait het CMD van het image (de eindeloze lus).
integratie_start() {
  local bron=${3:-rijksoverheid}
  docker rm -f "$integratie" "$nepbron" >/dev/null 2>&1 || true
  docker run -d --name "$nepbron" --network "$INSTALLATIE"_buiten --ip "$nepbron_adres" -e GEDRAG="$1" \
    -v "$PWD/tests/proxy:/proef:ro" --entrypoint python "$beeld" -I /proef/nepbron.py >/dev/null
  docker create --name "$integratie" --network "$INSTALLATIE"_koppeling --ip "$integratie_adres" \
    --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges:true \
    -e BRON="$bron" -e BRON_URL="http://$nepbron_adres:8000" -e LEES_INTERVAL="${LEES_INTERVAL:-1440}" \
    -e API_URL="http://$PROEF_TRAEFIK_KOPPELING:8081/api/v1" -e WP_APP_WACHTWOORD=nepgeheim-proef-niet-tonen \
    -v "${2:-$geheimvolume}":/run/secrets:ro "$integratiebeeld" "${@:4}" >/dev/null
  docker network connect --ip 10.214.63.20 "$INSTALLATIE"_buiten "$integratie"
  docker start "$integratie" >/dev/null
}
wacht_op_log() {  # wacht_op_log <tekst> <aantal> [halve seconden, standaard 60]: de integratiecontainer logde de tekst minstens zo vaak
  local _
  for _ in $(seq "${3:-60}"); do
    [[ $(docker logs "$integratie" 2>&1 | grep -cF -e "$1") -ge $2 ]] && return 0
    sleep 0.5
  done
  echo "FOUT '$1' komt niet $2 keer in het log van de integratiecontainer voor:"; docker logs "$integratie" 2>&1 | tail -5
  return 1
}

integratie_goed() {
  integratie_start goed
  wacht_op_log "Doorgegeven aan de planner: /bronnen/vakanties, status 200" 2 || return 1
  local n s
  n=$(sql "SELECT count(*) FROM vakantie WHERE herkomst = 'import'"); s=$(sql "SELECT count(*) FROM taakrun WHERE taak = 'lezen_rijksoverheid' AND status = 'geslaagd'")
  [[ $n == 4 && $s == 2 ]] || { echo "FOUT $n vakanties en $s runs, verwacht 4 en 2"; return 1; }
  echo "OK  de container las twee schooljaren van de nepbron en gaf ze via intern door: $n vakanties, $s runs in taakrun"
}
controle "integratie-rijksoverheid: lezen en doorgeven via intern (vakanties en taakrun)" integratie_goed

integratie_zonder_root_en_alleen_lezen() {
  local uid ro
  uid=$(docker exec "$integratie" id -u); ro=$(docker inspect -f '{{.HostConfig.ReadonlyRootfs}}' "$integratie")
  [[ $uid == 10001 && $ro == true ]] || { echo "FOUT uid $uid, alleen-lezen $ro"; return 1; }
  if docker exec "$integratie" python -c "open('/app/proef', 'w')" >/dev/null 2>&1; then
    echo "FOUT de container kan naar /app schrijven"; return 1
  fi
  echo "OK  de container draait als uid $uid (geen root) en kan niet schrijven in zijn bestandssysteem"
}
controle "integratie-rijksoverheid: zonder root en alleen-lezen" integratie_zonder_root_en_alleen_lezen

integratie_geen_geheimen() {
  local bewaard
  bewaard=$(sql "SELECT * FROM taakrun" ; sql "SELECT * FROM logregel"; sql "SELECT * FROM vakantie")
  if grep -qF -e nepgeheim-proef -e "$robot" <<<"$(docker logs "$integratie" 2>&1)$bewaard"; then
    echo "FOUT het nepgeheim of het token staat in het log van de container of in de database"; return 1
  fi
  echo "OK  het nepgeheim uit de omgeving en het token staan niet in het log van de container, taakrun, logregel of vakantie"
}
controle "integratie-rijksoverheid: geen nepgeheim en geen token in log of database" integratie_geen_geheimen

integratie_omleiding() {
  integratie_start omleiding
  wacht_op_log "Mislukte lezing gemeld: site_geweigerd, status 201" 1 || return 1
  local nepbronlog reden
  nepbronlog=$(docker logs "$nepbron" 2>&1)
  grep -q 'GET /v1/infotypes/schoolholidays/schoolyear/' <<<"$nepbronlog" \
    || { echo "FOUT positieve controle: de nepbron zag geen verzoek"; return 1; }
  grep -q 'GET /elders' <<<"$nepbronlog" && { echo "FOUT de container volgde de omleiding naar /elders"; return 1; }
  reden=$(sql "SELECT foutmelding FROM taakrun WHERE taak = 'lezen_rijksoverheid' AND status = 'mislukt' ORDER BY id DESC LIMIT 1")
  [[ $reden == site_geweigerd ]] || { echo "FOUT reden in taakrun is '$reden'"; return 1; }
  echo "OK  een 302 van de bron wordt niet gevolgd (geen verzoek naar /elders) en geeft site_geweigerd in taakrun"
}
controle "integratie-rijksoverheid: volgt geen omleiding" integratie_omleiding

integratie_druppel() {
  integratie_start druppel
  wacht_op_log "Lezen mislukt: site_onbereikbaar" 1 90 || return 1
  if docker logs "$integratie" 2>&1 | grep -qF "Doorgegeven aan de planner: /bronnen/vakanties"; then
    echo "FOUT na een mislukte lezing volgde toch een PUT op /bronnen/vakanties"; return 1
  fi
  echo "OK  een bron die om de 5 seconden één byte stuurt, houdt de container niet vast: site_onbereikbaar binnen de totale tijdgrens en geen PUT"
}
controle "integratie-rijksoverheid: een bron die druppelt geeft site_onbereikbaar" integratie_druppel

integratie_tokenbestand_met_twee_regels() {
  integratie_start goed "$geheimvolume2"
  wacht_op_log "De planner is niet bereikt" 1 || return 1
  if docker logs "$integratie" 2>&1 | grep -qF "$robot"; then
    echo "FOUT het token staat in het log van de container"; return 1
  fi
  [[ $(docker inspect -f '{{.State.Running}}' "$integratie") == true ]] \
    || { echo "FOUT de container is gestopt"; return 1; }
  echo "OK  een tokenbestand met twee regels: het token staat niet in het log en de container blijft draaien"
}
controle "integratie-rijksoverheid: tokenbestand met twee regels lekt niet" integratie_tokenbestand_met_twee_regels

# De integratiecontainer uitdordrecht (M3-05, #92, ADR-017): hetzelfde image met BRON=uitdordrecht en een eigen token met
# alleen evenementen:importeren. Hij leest pas een week na de start (criterium 3); de proef laat dat eerst zien met het
# CMD van het image en roept daarna lees_en_stuur één keer aan in dezelfde container (zonder root, alleen-lezen, op
# koppeling en buiten). De nepbron geeft evenementen in festival en dorpsfeest, één in allebei, en een lege categorie.
robot2=$(maak_token proef-uitdordrecht "$integratie_adres/32" evenementen:importeren)
[[ -n $robot2 ]] || { echo "FOUT token voor uitdordrecht maken mislukt"; cat "$fout" >&2; exit 1; }
docker volume create "$geheimvolume3" >/dev/null
docker run --rm --user root -v "$geheimvolume3":/s -e T="$robot2" --entrypoint python "$beeld" -I -c \
  'import os; open("/s/api_token", "w").write(os.environ["T"])'
docker volume create "$geheimvolume4" >/dev/null
docker run --rm --user root -v "$geheimvolume4":/s -e T="$robot2" --entrypoint python "$beeld" -I -c \
  'import os; open("/s/api_token", "w").write(os.environ["T"] + "\nnog-een-regel\n")'
eenmalig=(python -c 'import logging, os, sys
from datetime import date
from integratie.__main__ import instellingen, lees_en_stuur
logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")
lees_en_stuur(instellingen(os.environ), date.today())')
uitdordrecht_klaar() {  # uitdordrecht_klaar: wacht tot de eenmalige lezing stopt en geeft de exitcode
  local _
  for _ in $(seq 60); do
    [[ $(docker inspect -f '{{.State.Running}}' "$integratie") == false ]] && break
    sleep 0.5
  done
  docker inspect -f '{{.State.ExitCode}}' "$integratie"
}

uitdordrecht_wacht_een_week() {
  LEES_INTERVAL=60 integratie_start goed "$geheimvolume3" uitdordrecht
  wacht_op_log "De eerste lezing volgt over 10080 minuten" 1 || return 1
  sleep 3
  if docker logs "$nepbron" 2>&1 | grep -q 'GET '; then
    echo "FOUT de container las de bron direct na de start"; return 1
  fi
  echo "OK  met LEES_INTERVAL 60 wacht de container 10080 minuten en leest niet direct na de start"
}
controle "integratie-uitdordrecht: na een start eerst een week wachten" uitdordrecht_wacht_een_week

uitdordrecht_goed() {
  integratie_start goed "$geheimvolume3" uitdordrecht "${eenmalig[@]}"
  [[ $(uitdordrecht_klaar) == 0 ]] || { echo "FOUT de lezing stopte niet met exitcode 0"; docker logs "$integratie" 2>&1 | tail -5; return 1; }
  docker logs "$integratie" 2>&1 | grep -qF "Doorgegeven aan de planner: /bronnen/evenementen, status 200" \
    || { echo "FOUT geen geslaagde PUT op /bronnen/evenementen:"; docker logs "$integratie" 2>&1 | tail -5; return 1; }
  local n s z
  n=$(sql "SELECT string_agg(bron_sleutel, ',' ORDER BY bron_sleutel) FROM evenement WHERE herkomst = 'import'")
  z=$(sql "SELECT bool_and(zeker) FROM evenement WHERE herkomst = 'import'")
  s=$(sql "SELECT count(*) FROM taakrun WHERE taak = 'lezen_uitdordrecht' AND status = 'geslaagd'")
  [[ $n == uitdordrecht:9001,uitdordrecht:9002,uitdordrecht:9003,uitdordrecht:9004 && $z == t && $s == 1 ]] \
    || { echo "FOUT evenementen '$n', zeker '$z', $s runs"; return 1; }
  echo "OK  de container las drie categorieën en de titel Big Rivers Festival van de nepbron en gaf vier evenementen één keer door via intern (\"presents\" niet), zeker, 1 run"
}
controle "integratie-uitdordrecht: lezen en doorgeven via intern (evenement en taakrun)" uitdordrecht_goed

uitdordrecht_zonder_root_en_alleen_lezen() {
  local uid ro
  uid=$(docker inspect -f '{{.Config.User}}' "$integratie"); ro=$(docker inspect -f '{{.HostConfig.ReadonlyRootfs}}' "$integratie")
  [[ $uid == 10001 && $ro == true ]] || { echo "FOUT gebruiker $uid, alleen-lezen $ro"; return 1; }
  echo "OK  de container draait als gebruiker $uid (geen root) op een alleen-lezen bestandssysteem"
}
controle "integratie-uitdordrecht: zonder root en alleen-lezen" uitdordrecht_zonder_root_en_alleen_lezen

uitdordrecht_omleiding() {
  integratie_start omleiding "$geheimvolume3" uitdordrecht "${eenmalig[@]}"
  uitdordrecht_klaar >/dev/null
  wacht_op_log "Mislukte lezing gemeld: site_geweigerd, status 201" 1 || return 1
  local nepbronlog
  nepbronlog=$(docker logs "$nepbron" 2>&1)
  grep -q 'GET /wp-json/tribe/events/v1/events' <<<"$nepbronlog" \
    || { echo "FOUT positieve controle: de nepbron zag geen verzoek"; return 1; }
  grep -q 'GET /elders' <<<"$nepbronlog" && { echo "FOUT de container volgde de omleiding naar /elders"; return 1; }
  [[ $(sql "SELECT foutmelding FROM taakrun WHERE taak = 'lezen_uitdordrecht' ORDER BY id DESC LIMIT 1") == site_geweigerd ]] \
    || { echo "FOUT geen site_geweigerd in taakrun"; return 1; }
  echo "OK  een 302 van de bron wordt niet gevolgd en geeft site_geweigerd in taakrun (taak lezen_uitdordrecht)"
}
controle "integratie-uitdordrecht: volgt geen omleiding" uitdordrecht_omleiding

uitdordrecht_druppel() {
  integratie_start druppel "$geheimvolume3" uitdordrecht "${eenmalig[@]}"
  wacht_op_log "Lezen mislukt: site_onbereikbaar" 1 90 || return 1
  if docker logs "$integratie" 2>&1 | grep -qF "Doorgegeven aan de planner: /bronnen/evenementen"; then
    echo "FOUT na een mislukte lezing volgde toch een PUT op /bronnen/evenementen"; return 1
  fi
  echo "OK  een bron die druppelt, houdt de container niet vast: site_onbereikbaar binnen de tijdgrens en geen PUT"
}
controle "integratie-uitdordrecht: een bron die druppelt geeft site_onbereikbaar" uitdordrecht_druppel

uitdordrecht_tokenbestand_met_twee_regels() {
  integratie_start goed "$geheimvolume4" uitdordrecht "${eenmalig[@]}"
  [[ $(uitdordrecht_klaar) == 0 ]] || { echo "FOUT de lezing stopte met een uitzondering"; return 1; }
  wacht_op_log "De planner is niet bereikt" 1 || return 1
  if grep -qF -e "$robot2" -e nepgeheim-proef <<<"$(docker logs "$integratie" 2>&1)$(sql "SELECT * FROM taakrun")"; then
    echo "FOUT het token of het nepgeheim staat in het log van de container of in taakrun"; return 1
  fi
  echo "OK  een tokenbestand met twee regels: geen uitzondering naar buiten, het token staat niet in het log of in taakrun"
}
controle "integratie-uitdordrecht: tokenbestand met twee regels lekt niet" uitdordrecht_tokenbestand_met_twee_regels

# De integratiecontainer wordpress (M4-03, #161, ADR-012): hetzelfde image met BRON=wordpress en een eigen token met het
# recht site:importeren. Zonder WP_GEBRUIKER en zonder wachtwoordbestand in /run/secrets: hij leest alleen. De routes
# `GET /site/leesverzoek` en `PUT /site/activiteiten` komen met M4-02; tot dan geeft de echte API op die aanroepen een 404, en de
# proef wacht op de aanroep zelf (status 200 of een fout), niet op wat de planner ermee doet. Met M4-02 kan elke controle
# daarnaast de database toetsen (activiteit, taakrun lezen_wordpress), zoals uitdordrecht hierboven.
robot3=$(maak_token proef-wordpress "$integratie_adres/32")
[[ -n $robot3 ]] || { echo "FOUT token voor wordpress maken mislukt"; cat "$fout" >&2; exit 1; }
docker volume create "$geheimvolume5" >/dev/null
docker run --rm --user root -v "$geheimvolume5":/s -e T="$robot3" --entrypoint python "$beeld" -I -c \
  'import os; open("/s/api_token", "w").write(os.environ["T"])'

wordpress_zonder_gebruiker() {
  integratie_start goed "$geheimvolume5" wordpress
  wacht_op_log "/site/activiteiten, status" 1 || return 1
  local nepbronlog van uid ro
  nepbronlog=$(docker logs "$nepbron" 2>&1); van="$(date +%Y | awk '{print $1 - 1}')-01-01"
  for pad in events categories tags venues organizers; do
    grep -q "GET /wp-json/tribe/events/v1/$pad?" <<<"$nepbronlog" || { echo "FOUT de nepbron zag geen verzoek aan $pad"; return 1; }
  done
  grep -q "GET /wp-json/tribe/events/v1/events?.*start_date=$van" <<<"$nepbronlog" \
    || { echo "FOUT het venster begint niet op $van"; return 1; }
  grep -q 'GET /wp-json/tribe/events/v1/categories?.*hide_empty=0' <<<"$nepbronlog" \
    || { echo "FOUT de categorieën worden niet met hide_empty=0 gevraagd"; return 1; }
  [[ $(docker exec "$integratie" ls /run/secrets) == api_token ]] || { echo "FOUT er staat meer dan het token in /run/secrets"; return 1; }
  uid=$(docker inspect -f '{{.Config.User}}' "$integratie"); ro=$(docker inspect -f '{{.HostConfig.ReadonlyRootfs}}' "$integratie")
  [[ $uid == 10001 && $ro == true && $(docker inspect -f '{{.State.Running}}' "$integratie") == true ]] \
    || { echo "FOUT gebruiker $uid, alleen-lezen $ro, of de container draait niet"; return 1; }
  if grep -qF -e "$robot3" -e nepgeheim-proef <<<"$(docker logs "$integratie" 2>&1)"; then
    echo "FOUT het token of het nepgeheim staat in het log van de container"; return 1
  fi
  echo "OK  zonder WP_GEBRUIKER en zonder wachtwoordbestand start de container, leest hij evenementen en de vier keuzelijsten vanaf $van zonder inlog en roept hij de planner aan; geen root, alleen-lezen, geen token in het log"
}
controle "integratie-wordpress: zonder WP_GEBRUIKER alleen lezen" wordpress_zonder_gebruiker

wordpress_omleiding() {
  integratie_start omleiding "$geheimvolume5" wordpress
  wacht_op_log "Lezen mislukt: site_onleesbaar" 1 || return 1
  local nepbronlog
  nepbronlog=$(docker logs "$nepbron" 2>&1)
  grep -q 'GET /wp-json/tribe/events/v1/events' <<<"$nepbronlog" \
    || { echo "FOUT positieve controle: de nepbron zag geen verzoek"; return 1; }
  grep -q 'GET /elders' <<<"$nepbronlog" && { echo "FOUT de container volgde de omleiding naar /elders"; return 1; }
  if docker logs "$integratie" 2>&1 | grep -qF "Doorgegeven aan de planner: /site/activiteiten"; then
    echo "FOUT na een mislukte lezing volgde toch een PUT op /site/activiteiten"; return 1
  fi
  echo "OK  een 302 van de site wordt niet gevolgd, geeft site_onleesbaar en er gaat niets door"
}
controle "integratie-wordpress: volgt geen omleiding" wordpress_omleiding

echo "Klaar in $((SECONDS - start)) s."
if ((${#fouten[@]})); then
  printf 'Mislukte controles (%d):\n' "${#fouten[@]}"; printf '  %s\n' "${fouten[@]}"; exit 1
fi
echo "Alle controles geslaagd."
