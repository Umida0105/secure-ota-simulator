#!/usr/bin/env bash
#
# Create and sign the update manifest for a firmware package.
#
# Usage: scripts/sign-package.sh <firmware-file> <version> <hardware-id> [output-dir]
#
# Writes manifest.json (version, hardware_id, size, sha256, timestamp) and
# manifest.sig, a raw 64-byte Ed25519 signature over the exact bytes of
# manifest.json. The output directory defaults to the directory that contains
# the firmware file.

set -euo pipefail

die() {
  printf 'Error: %s\n' "$*" >&2
  exit 1
}

if [[ $# -lt 3 || $# -gt 4 ]]; then
  printf 'Usage: %s <firmware-file> <version> <hardware-id> [output-dir]\n' "$0" >&2
  exit 2
fi

firmware="$1"
version="$2"
hardware_id="$3"
output_dir="${4:-$(dirname -- "$firmware")}"

root_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
private_key="$root_dir/certs/signing_private.pem"
public_key="$root_dir/certs/signing_public.pem"

command -v openssl >/dev/null 2>&1 || die 'openssl is required but was not found'
[[ -f "$firmware" ]] || die "firmware file not found: $firmware"
[[ "$version" =~ ^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$ ]] ||
  die "version must have the form MAJOR.MINOR.PATCH: $version"
[[ "$hardware_id" =~ ^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$ ]] ||
  die "invalid hardware ID: $hardware_id"
[[ -s "$firmware" ]] || die "firmware file is empty: $firmware"
[[ -f "$private_key" && -f "$public_key" ]] ||
  die 'signing key pair not found; run scripts/generate-certs.sh first'

mkdir -p "$output_dir"
work_dir="$(mktemp -d "$output_dir/.signing.XXXXXX")"
trap 'rm -rf "$work_dir"' EXIT

size="$(wc -c < "$firmware" | tr -d '[:space:]')"
sha256="$(openssl dgst -sha256 -r < "$firmware" | cut -d ' ' -f 1)"
[[ "$sha256" =~ ^[0-9a-f]{64}$ ]] || die 'failed to compute the SHA-256 digest'
timestamp="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

printf '{\n  "version": "%s",\n  "hardware_id": "%s",\n  "size": %s,\n  "sha256": "%s",\n  "timestamp": "%s"\n}\n' \
  "$version" "$hardware_id" "$size" "$sha256" "$timestamp" > "$work_dir/manifest.json"

# Ed25519 signs the message itself, so the manifest is passed unhashed (-rawin).
openssl pkeyutl -sign -rawin -inkey "$private_key" \
  -in "$work_dir/manifest.json" -out "$work_dir/manifest.sig"

# Confirm that the published public key accepts the signature.
openssl pkeyutl -verify -rawin -pubin -inkey "$public_key" \
  -in "$work_dir/manifest.json" -sigfile "$work_dir/manifest.sig" >/dev/null ||
  die 'signature verification failed; the signing key pair may not match'

mv -f "$work_dir/manifest.json" "$work_dir/manifest.sig" "$output_dir/"

echo "Signed firmware $version for $hardware_id ($size bytes, sha256: $sha256)"
echo "Files written to $output_dir: manifest.json, manifest.sig"
