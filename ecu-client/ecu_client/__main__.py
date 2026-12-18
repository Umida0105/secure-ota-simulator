"""Entry point: boot, then poll for updates."""

import http.client
import logging
import os
import signal
import sys
import time

from .config import Config
from .manifest import UpdateRejected
from .updater import Updater

log = logging.getLogger("ecu_client")


def reboot() -> None:
    """Simulate a reboot by replacing the process. Only on-disk state survives."""
    log.info("REBOOTING")
    logging.shutdown()
    os.execv(sys.executable, [sys.executable, "-m", "ecu_client"])


def main() -> int:
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    config = Config.from_env()
    logging.basicConfig(
        stream=sys.stdout,
        level=logging.INFO,
        format=f"%(asctime)s [{config.ecu_id}] %(levelname)s %(message)s",
    )

    updater = Updater(config)
    if updater.boot():
        reboot()

    while True:
        succeeded = False
        try:
            if updater.update():
                reboot()
            succeeded = True
        except UpdateRejected as error:
            log.error("UPDATE REJECTED: %s", error)
        except (OSError, http.client.HTTPException) as error:
            log.warning("Update check failed: %s", error)
        if config.run_once:
            return 0 if succeeded else 1
        time.sleep(config.poll_interval)


if __name__ == "__main__":
    sys.exit(main())
