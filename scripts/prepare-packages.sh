#!/usr/bin/env bash
#
# Build dummy firmware packages and publish the newest one as the current release.
#
# Usage: scripts/prepare-packages.sh [output-dir]
#
# Creates firmware-v1.0.0.tar.gz and firmware-v1.1.0.tar.gz, then signs a
# manifest for v1.1.0. The output directory defaults to ota-server/packages.
# Set HARDWARE_ID to target different hardware (default: sim-ecu-gen1).

set -euo pipefail

readonly VERSIONS=(1.0.0 1.1.0)
readonly LATEST=1.1.0
hardware_id="${HARDWARE_ID:-sim-ecu-gen1}"

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
output_dir="${1:-$script_dir/../ota-server/packages}"
mkdir -p "$output_dir"
output_dir="$(cd "$output_dir" && pwd)"

work_dir="$(mktemp -d "$output_dir/.build.XXXXXX")"
trap 'rm -rf "$work_dir"' EXIT

for version in "${VERSIONS[@]}"; do
  package="firmware-v$version.tar.gz"
  mkdir "$work_dir/$version"
  printf '%s\n' "$version" > "$work_dir/$version/VERSION"
  printf '%s\n' "$hardware_id" > "$work_dir/$version/HARDWARE_ID"
  head -c 65536 /dev/urandom > "$work_dir/$version/payload.bin"
  tar -czf - -C "$work_dir/$version" VERSION HARDWARE_ID payload.bin > "$work_dir/$package"
  mv -f "$work_dir/$package" "$output_dir/$package"
  echo "Built $package"
done

"$script_dir/sign-package.sh" \
  "$output_dir/firmware-v$LATEST.tar.gz" "$LATEST" "$hardware_id" "$output_dir"
