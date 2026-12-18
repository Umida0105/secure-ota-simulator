"""Boot handling and the update workflow."""

import logging

from .config import Config
from .manifest import (
    Manifest,
    UpdateRejected,
    authenticate,
    load_public_key,
    parse_version,
)
from .slots import SlotStore
from .transport import GatewayClient

MAX_BOOT_ATTEMPTS = 3
_MAX_MANIFEST_SIZE = 16 * 1024
_SIGNATURE_SIZE = 64

log = logging.getLogger(__name__)


class Updater:
    def __init__(self, config: Config) -> None:
        self._config = config
        self._public_key = load_public_key(config.secrets_dir / "signing_public.pem")
        self._gateway = GatewayClient(config)
        self._store = SlotStore(config.state_dir, config.factory_version)

    def boot(self) -> bool:
        """Finish a pending trial. Return True if a reboot is required."""
        state = self._store.state
        if not state.trial:
            log.info("BOOT: %s, version %s", state.active, state.version)
            return False

        if state.boot_attempts >= MAX_BOOT_ATTEMPTS:
            failure = "boot attempts exhausted"
        else:
            self._store.record_boot_attempt()
            log.info(
                "TRIAL BOOT: %s, version %s (attempt %d of %d)",
                state.active,
                state.version,
                self._store.state.boot_attempts,
                MAX_BOOT_ATTEMPTS,
            )
            failure = self._health_failure()

        if failure is None:
            self._store.commit()
            log.info("UPDATE COMMITTED: %s, version %s", state.active, state.version)
            return False

        log.error("HEALTH CHECK FAILED: %s", failure)
        log.warning("ROLLBACK STARTED: %s -> %s", state.active, state.inactive)
        self._store.roll_back()
        restored = self._store.state
        log.warning(
            "ROLLBACK COMPLETE: %s is active, version %s",
            restored.active,
            restored.version,
        )
        return True

    def _health_failure(self) -> str | None:
        """Return the reason the trial image is unhealthy, or None."""
        slot = self._store.state.active
        try:
            manifest = authenticate(*self._store.read_manifest(slot), self._public_key)
            self._store.verify_image(slot, manifest)
        except (UpdateRejected, OSError) as error:
            return str(error)
        if self._config.simulate_crash:
            return "simulated crash (SIMULATE_CRASH_AFTER_BOOT=true)"
        return None

    def update(self) -> bool:
        """Install a newer release if available. Return True if a reboot is required."""
        raw = self._gateway.fetch("/api/v1/manifest", _MAX_MANIFEST_SIZE)
        signature = self._gateway.fetch("/api/v1/manifest.sig", _SIGNATURE_SIZE)
        manifest = authenticate(raw, signature, self._public_key)
        log.info("Manifest signature verified: version %s", manifest.version)

        if not self._is_applicable(manifest):
            return False

        log.info("Downloading version %s to %s", manifest.version, self._store.state.inactive)
        image = self._gateway.stream(
            f"/api/v1/packages/{manifest.package_name}", manifest.size
        )
        try:
            self._store.stage(manifest, raw, signature, image)
        except Exception:
            self._store.clear_inactive()
            raise
        log.info("Image verified: %d bytes, sha256 %s", manifest.size, manifest.sha256)

        self._store.activate_trial(manifest.version)
        log.info("Switched to %s for a trial boot", self._store.state.active)
        return True

    def _is_applicable(self, manifest: Manifest) -> bool:
        """Check compatibility. Return False if there is nothing to install."""
        state = self._store.state
        if manifest.hardware_id != self._config.hardware_id:
            raise UpdateRejected(
                f"update is for hardware {manifest.hardware_id!r}, "
                f"not {self._config.hardware_id!r}"
            )
        if manifest.size > self._config.max_image_size:
            raise UpdateRejected(
                f"image size {manifest.size} exceeds the slot capacity "
                f"of {self._config.max_image_size} bytes"
            )
        offered, current = parse_version(manifest.version), parse_version(state.version)
        if offered < current:
            raise UpdateRejected(
                f"downgrade from {state.version} to {manifest.version} is not allowed"
            )
        if offered == current:
            log.info("Version %s is already installed", manifest.version)
            return False
        if manifest.version == state.failed_version:
            log.warning("Skipping version %s: it was rolled back", manifest.version)
            return False
        return True
