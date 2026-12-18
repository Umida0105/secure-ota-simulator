"""A/B slot storage and the persistent boot state."""

import hashlib
import json
import os
import shutil
from collections.abc import Iterable
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from .manifest import Manifest, UpdateRejected

SLOT_A = "slot_a"
SLOT_B = "slot_b"

MANIFEST_FILE = "manifest.json"
SIGNATURE_FILE = "manifest.sig"
IMAGE_FILE = "firmware.tar.gz"


@dataclass(frozen=True)
class BootState:
    active: str
    versions: dict[str, str | None]
    trial: bool = False
    boot_attempts: int = 0
    failed_version: str | None = None

    @property
    def inactive(self) -> str:
        return SLOT_B if self.active == SLOT_A else SLOT_A

    @property
    def version(self) -> str | None:
        return self.versions[self.active]


def _fsync_dir(path: Path) -> None:
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _write_synced(path: Path, chunks: Iterable[bytes]) -> None:
    with path.open("wb") as file:
        for chunk in chunks:
            file.write(chunk)
        file.flush()
        os.fsync(file.fileno())


class SlotStore:
    """Every state change is one atomic replacement of state.json."""

    def __init__(self, root: Path, factory_version: str) -> None:
        self._slots = root / "slots"
        self._state_file = root / "state.json"
        for slot in (SLOT_A, SLOT_B):
            (self._slots / slot).mkdir(parents=True, exist_ok=True)
        if self._state_file.exists():
            self.state = BootState(**json.loads(self._state_file.read_text()))
        else:
            self._save(
                BootState(active=SLOT_A, versions={SLOT_A: factory_version, SLOT_B: None})
            )

    def _save(self, state: BootState) -> None:
        temporary = self._state_file.with_suffix(".tmp")
        _write_synced(temporary, [json.dumps(asdict(state), indent=2).encode()])
        os.replace(temporary, self._state_file)
        _fsync_dir(self._state_file.parent)
        self.state = state

    def stage(
        self,
        manifest: Manifest,
        raw_manifest: bytes,
        signature: bytes,
        image: Iterable[bytes],
    ) -> None:
        """Write an update to the inactive slot and verify it there."""
        slot = self.state.inactive
        directory = self._slots / slot
        self.clear_inactive()
        _write_synced(directory / MANIFEST_FILE, [raw_manifest])
        _write_synced(directory / SIGNATURE_FILE, [signature])
        _write_synced(directory / IMAGE_FILE, image)
        _fsync_dir(directory)
        self.verify_image(slot, manifest)

    def clear_inactive(self) -> None:
        directory = self._slots / self.state.inactive
        shutil.rmtree(directory)
        directory.mkdir()

    def read_manifest(self, slot: str) -> tuple[bytes, bytes]:
        directory = self._slots / slot
        return (
            (directory / MANIFEST_FILE).read_bytes(),
            (directory / SIGNATURE_FILE).read_bytes(),
        )

    def verify_image(self, slot: str, manifest: Manifest) -> None:
        path = self._slots / slot / IMAGE_FILE
        size = path.stat().st_size
        if size != manifest.size:
            raise UpdateRejected(
                f"image size {size} does not match the signed size {manifest.size}"
            )
        with path.open("rb") as file:
            digest = hashlib.file_digest(file, "sha256").hexdigest()
        if digest != manifest.sha256:
            raise UpdateRejected("image SHA-256 digest does not match the manifest")

    def activate_trial(self, version: str) -> None:
        slot = self.state.inactive
        self._save(
            replace(
                self.state,
                active=slot,
                versions={**self.state.versions, slot: version},
                trial=True,
                boot_attempts=0,
            )
        )

    def record_boot_attempt(self) -> None:
        self._save(replace(self.state, boot_attempts=self.state.boot_attempts + 1))

    def commit(self) -> None:
        self._save(
            replace(self.state, trial=False, boot_attempts=0, failed_version=None)
        )

    def roll_back(self) -> None:
        self._save(
            replace(
                self.state,
                active=self.state.inactive,
                trial=False,
                boot_attempts=0,
                failed_version=self.state.version,
            )
        )
