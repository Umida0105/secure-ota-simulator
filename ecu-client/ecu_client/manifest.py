"""Update manifest authentication and validation."""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import load_pem_public_key

_VERSION = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)", re.ASCII)
_SHA256 = re.compile(r"[0-9a-f]{64}")


class UpdateRejected(Exception):
    """The offered update failed a security or compatibility check."""


def parse_version(value: str) -> tuple[int, int, int]:
    match = _VERSION.fullmatch(value)
    if match is None:
        raise ValueError(f"invalid version: {value!r}")
    major, minor, patch = match.groups()
    return int(major), int(minor), int(patch)


@dataclass(frozen=True)
class Manifest:
    version: str
    hardware_id: str
    size: int
    sha256: str

    @property
    def package_name(self) -> str:
        return f"firmware-v{self.version}.tar.gz"


def load_public_key(path: Path) -> Ed25519PublicKey:
    key = load_pem_public_key(path.read_bytes())
    if not isinstance(key, Ed25519PublicKey):
        raise TypeError(f"{path} is not an Ed25519 public key")
    return key


def authenticate(raw: bytes, signature: bytes, key: Ed25519PublicKey) -> Manifest:
    """Verify the signature over the raw bytes, and only then parse them."""
    try:
        key.verify(signature, raw)
    except InvalidSignature:
        raise UpdateRejected("manifest signature is invalid") from None

    try:
        data = json.loads(raw)
        manifest = Manifest(
            version=data["version"],
            hardware_id=data["hardware_id"],
            size=data["size"],
            sha256=data["sha256"],
        )
        parse_version(manifest.version)
        valid = (
            isinstance(manifest.hardware_id, str)
            and type(manifest.size) is int
            and manifest.size > 0
            and _SHA256.fullmatch(manifest.sha256) is not None
        )
    except (ValueError, KeyError, TypeError) as error:
        raise UpdateRejected(f"manifest is malformed: {error!r}") from error
    if not valid:
        raise UpdateRejected("manifest contains an invalid field")
    return manifest
