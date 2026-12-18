#!/usr/bin/env bash
#
# End-to-end test: update, mTLS enforcement, rollback, and update rejection.
#
# Usage: tests/test_rollback.sh
#
# Runs in its own Compose project with its own packages and volumes, so it does
# not affect a running simulator. Certificates are generated if none exist.

set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

packages="$(mktemp -d tests/.tmp.XXXXXX)"
export PACKAGES_DIR="./$packages"
export COMPOSE_PROJECT_NAME="ota-test-$$"
HOST_UID="${HOST_UID:-$(id -u)}"
export HOST_UID

passed=0
failed=0

cleanup() {
  local status=$?
  trap - EXIT
  if [[ $status -ne 0 ]]; then
    echo '--- Service logs ---'
    docker compose logs --no-color --tail 60 || true
  fi
  docker compose down --volumes --rmi local --timeout 3 >/dev/null 2>&1 || true
  rm -rf "$packages"
  exit "$status"
}
trap cleanup EXIT

check() {
  local description="$1"
  shift
  if "$@"; then
    echo "PASS: $description"
    passed=$((passed + 1))
  else
    echo "FAIL: $description"
    failed=$((failed + 1))
  fi
}

logs_contain() {
  local logs
  logs="$(docker compose logs --no-color "$1")"
  grep -qF -- "$2" <<< "$logs"
}

wait_for_log() {
  local deadline=$((SECONDS + 45))
  until logs_contain "$1" "$2"; do
    if ((SECONDS >= deadline)); then
      return 1
    fi
    sleep 1
  done
}

# state_is <service> <active slot> <version> <failed version or None>
state_is() {
  local actual
  actual="$(docker compose exec -T "$1" python -c '
import json
s = json.load(open("/var/lib/ecu/state.json"))
print(s["active"], s["versions"][s["active"]], s["trial"], s["failed_version"])
' | tr -d '\r')"
  [[ "$actual" == "$2 $3 False $4" ]] || {
    echo "  unexpected state: $actual"
    return 1
  }
}

# http_status <path> <with-cert|without-cert>: request through the gateway.
http_status() {
  docker compose exec -T ecu-01 python -c '
import http.client, ssl, sys
context = ssl.create_default_context(cafile="/run/secrets/ca.crt")
if sys.argv[2] == "with-cert":
    context.load_cert_chain("/run/secrets/client.crt", "/run/secrets/client.key")
connection = http.client.HTTPSConnection("gateway", timeout=10, context=context)
connection.request("GET", sys.argv[1])
print(connection.getresponse().status)
' "$1" "$2" | tr -d '\r'
}

# status_is <expected status> <path> <with-cert|without-cert>
status_is() {
  local actual
  actual="$(http_status "$2" "$3")"
  [[ "$actual" == "$1" ]] || {
    echo "  expected HTTP $1, got $actual"
    return 1
  }
}

# Neither the server's name nor its address may be reachable from an ECU.
server_is_isolated() {
  local address
  address="$(docker inspect --format \
    '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' \
    "$(docker compose ps -q ota-server)")"
  [[ -n "$address" ]] || return 1
  docker compose exec -T ecu-01 python -c '
import socket, sys
for host in ("ota-server", sys.argv[1]):
    try:
        socket.create_connection((host, 8080), timeout=2).close()
    except OSError:
        continue
    sys.exit(f"  {host} is reachable from the fleet network")
' "$address"
}

# rejected <expected message> [docker compose run options...]
# Runs one update cycle on a fresh ECU and expects the update to be refused
# without changing the active slot.
rejected() {
  local message="$1" output status=0
  shift
  output="$(docker compose run --rm --no-deps -T \
    -e RUN_ONCE=true -e STATE_DIR=/tmp/ecu "$@" ecu-01 2>&1)" || status=$?
  if [[ $status -ne 1 ]] ||
    ! grep -qF "UPDATE REJECTED: $message" <<< "$output" ||
    grep -qF 'Switched to' <<< "$output"; then
    printf '  exit status %s, output:\n%s\n' "$status" "$output"
    return 1
  fi
}

echo '== Preparing =='
if [[ ! -e certs/ca.crt ]]; then
  scripts/generate-certs.sh
fi
scripts/prepare-packages.sh "$packages"

# Stop Git Bash on Windows from rewriting container paths. The scripts above rely
# on that conversion, so it is disabled only from here on.
export MSYS_NO_PATHCONV=1
docker compose up --build --detach --quiet-pull

echo '== Update and rollback =='
check 'ecu-01 commits the update' \
  wait_for_log ecu-01 'UPDATE COMMITTED: slot_b, version 1.1.0'
check 'ecu-01 runs 1.1.0 from slot_b' state_is ecu-01 slot_b 1.1.0 None
check 'ecu-02-faulty boots the update on trial' \
  wait_for_log ecu-02-faulty 'TRIAL BOOT: slot_b, version 1.1.0'
check 'ecu-02-faulty detects the simulated crash' \
  wait_for_log ecu-02-faulty 'HEALTH CHECK FAILED: simulated crash'
check 'ecu-02-faulty rolls back' \
  wait_for_log ecu-02-faulty 'ROLLBACK COMPLETE: slot_a is active, version 1.0.0'
check 'ecu-02-faulty does not retry the failed version' \
  wait_for_log ecu-02-faulty 'Skipping version 1.1.0: it was rolled back'
check 'ecu-02-faulty runs 1.0.0 from slot_a' state_is ecu-02-faulty slot_a 1.0.0 1.1.0

docker compose restart --timeout 3 ecu-02-faulty >/dev/null 2>&1
check 'the rollback survives a container restart' \
  state_is ecu-02-faulty slot_a 1.0.0 1.1.0

echo '== Access control =='
check 'a request with a client certificate is accepted' status_is 200 /health with-cert
check 'a request without a client certificate is rejected' \
  status_is 400 /health without-cert
check 'an unknown package name is not found' \
  status_is 404 /api/v1/packages/manifest.json with-cert
check 'ECUs cannot bypass the gateway' server_is_isolated

echo '== Update rejection =='
check 'an update for other hardware is rejected' \
  rejected 'update is for hardware' -e HARDWARE_ID=other-hardware
check 'an image larger than the slot is rejected' \
  rejected 'image size' -e MAX_IMAGE_SIZE=1024
check 'a downgrade is rejected' \
  rejected 'downgrade from 2.0.0' -e FACTORY_VERSION=2.0.0

image="$packages/firmware-v1.1.0.tar.gz"
cp "$image" "$packages/original"
printf 'x' >> "$image"
check 'an image longer than its signed size is rejected' \
  rejected '/api/v1/packages/firmware-v1.1.0.tar.gz exceeds the limit'

size="$(wc -c < "$packages/original" | tr -d '[:space:]')"
head -c "$size" /dev/zero > "$image"
check 'an image with the wrong digest is rejected' rejected 'image SHA-256 digest'
cp "$packages/original" "$image"

sed 's/1\.1\.0/9.9.9/' "$packages/manifest.json" > "$packages/manifest.tmp"
mv -f "$packages/manifest.tmp" "$packages/manifest.json"
check 'a tampered manifest is rejected' rejected 'manifest signature is invalid'

echo "== $passed passed, $failed failed =="
[[ $failed -eq 0 ]]
