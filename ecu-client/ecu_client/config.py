"""Client configuration, read from environment variables."""

import os
from dataclasses import dataclass
from pathlib import Path

from .manifest import parse_version


def _flag(name: str) -> bool:
    value = os.environ.get(name, "false").strip().lower()
    if value not in ("true", "false"):
        raise ValueError(f"{name} must be 'true' or 'false'")
    return value == "true"


@dataclass(frozen=True)
class Config:
    ecu_id: str
    hardware_id: str
    factory_version: str
    gateway_host: str
    gateway_port: int
    secrets_dir: Path
    state_dir: Path
    max_image_size: int
    poll_interval: float
    run_once: bool
    simulate_crash: bool

    @classmethod
    def from_env(cls) -> "Config":
        env = os.environ
        config = cls(
            ecu_id=env["ECU_ID"],
            hardware_id=env["HARDWARE_ID"],
            factory_version=env.get("FACTORY_VERSION", "1.0.0"),
            gateway_host=env.get("GATEWAY_HOST", "gateway"),
            gateway_port=int(env.get("GATEWAY_PORT", "443")),
            secrets_dir=Path(env.get("SECRETS_DIR", "/run/secrets")),
            state_dir=Path(env.get("STATE_DIR", "/var/lib/ecu")),
            max_image_size=int(env.get("MAX_IMAGE_SIZE", str(16 * 1024 * 1024))),
            poll_interval=float(env.get("POLL_INTERVAL", "30")),
            run_once=_flag("RUN_ONCE"),
            simulate_crash=_flag("SIMULATE_CRASH_AFTER_BOOT"),
        )
        parse_version(config.factory_version)
        return config
