#!/usr/bin/env bash
#
# Generate the simulator PKI and the Ed25519 firmware signing key pair.
#
# Usage: scripts/generate-certs.sh [--force]
#
# Output (certs/):
#   ca.crt, ca.key                            Root CA
#   server.crt, server.key                    Nginx gateway
#   ecu-01.crt, ecu-01.key                    Virtual vehicle 1
#   ecu-02.crt, ecu-02.key                    Virtual vehicle 2
#   signing_private.pem, signing_public.pem   Firmware signing key pair
#
# For simulation only. Private keys are stored unencrypted.

set -euo pipefail
umask 077

# Stop Git Bash on Windows from rewriting certificate subjects as file paths.
export MSYS2_ARG_CONV_EXCL='/O='

readonly CA_DAYS=3650
readonly LEAF_DAYS=365
readonly ORG='Secure OTA Simulator'
readonly ECUS=(ecu-01 ecu-02)

die() {
  printf 'Error: %s\n' "$*" >&2
  exit 1
}

force=false
case "${1:-}" in
  '') ;;
  --force) force=true ;;
  -h | --help)
    printf 'Usage: %s [--force]\n' "$0"
    exit 0
    ;;
  *) die "unknown argument: $1 (usage: $0 [--force])" ;;
esac

command -v openssl >/dev/null 2>&1 || die 'openssl is required but was not found'

root_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cert_dir="$root_dir/certs"
mkdir -p "$cert_dir"

outputs=(ca.crt ca.key server.crt server.key signing_private.pem signing_public.pem)
for ecu in "${ECUS[@]}"; do
  outputs+=("$ecu.crt" "$ecu.key")
done

if [[ "$force" != true ]]; then
  for file in "${outputs[@]}"; do
    [[ ! -e "$cert_dir/$file" ]] ||
      die "certs/$file already exists; use --force to replace all keys and certificates"
  done
fi

# Build everything in a staging directory so a failure never leaves a partial PKI.
work_dir="$(mktemp -d "$cert_dir/.staging.XXXXXX")"
trap 'rm -rf "$work_dir"' EXIT
cd "$work_dir"

cat > openssl.cnf <<'CONF'
[req]
distinguished_name = dn
prompt = no

[dn]

[ca]
basicConstraints = critical, CA:TRUE, pathlen:0
keyUsage = critical, keyCertSign, cRLSign
subjectKeyIdentifier = hash

[server]
basicConstraints = critical, CA:FALSE
keyUsage = critical, digitalSignature
extendedKeyUsage = serverAuth
subjectAltName = DNS:gateway, DNS:localhost
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid

[client]
basicConstraints = critical, CA:FALSE
keyUsage = critical, digitalSignature
extendedKeyUsage = clientAuth
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid
CONF

new_ec_key() {
  openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out "$1"
}

# issue_cert <name> <common name> <extension section>
issue_cert() {
  local name="$1" common_name="$2" section="$3"

  new_ec_key "$name.key"
  openssl req -new -sha256 -config openssl.cnf \
    -key "$name.key" -subj "/O=$ORG/CN=$common_name" -out "$name.csr"
  openssl x509 -req -sha256 -days "$LEAF_DAYS" -in "$name.csr" \
    -CA ca.crt -CAkey ca.key -set_serial "0x$(openssl rand -hex 16)" \
    -extfile openssl.cnf -extensions "$section" -out "$name.crt"
}

echo 'Generating root CA...'
new_ec_key ca.key
openssl req -x509 -new -sha256 -days "$CA_DAYS" -config openssl.cnf \
  -extensions ca -key ca.key -subj "/O=$ORG/CN=$ORG Root CA" -out ca.crt

echo 'Generating gateway certificate...'
issue_cert server gateway server
openssl verify -CAfile ca.crt -purpose sslserver server.crt

for ecu in "${ECUS[@]}"; do
  echo "Generating client certificate for $ecu..."
  issue_cert "$ecu" "$ecu" client
  openssl verify -CAfile ca.crt -purpose sslclient "$ecu.crt"
done

echo 'Generating Ed25519 firmware signing key pair...'
openssl genpkey -algorithm ED25519 -out signing_private.pem
openssl pkey -in signing_private.pem -pubout -out signing_public.pem

chmod 600 ./*.key signing_private.pem
chmod 644 ./*.crt signing_public.pem

for file in "${outputs[@]}"; do
  mv -f "$file" "$cert_dir/$file"
done

echo "Done. Files written to $cert_dir"
