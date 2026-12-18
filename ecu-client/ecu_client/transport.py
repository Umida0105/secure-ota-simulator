"""mTLS connection to the OTA gateway."""

import http.client
import ssl
from collections.abc import Iterator
from contextlib import closing

from .config import Config
from .manifest import UpdateRejected

_TIMEOUT = 10
_CHUNK_SIZE = 64 * 1024


class GatewayClient:
    """Fetches resources over TLS 1.3. Redirects are never followed."""

    def __init__(self, config: Config) -> None:
        self._host = config.gateway_host
        self._port = config.gateway_port
        # PROTOCOL_TLS_CLIENT enables certificate and host name verification.
        self._context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        self._context.minimum_version = ssl.TLSVersion.TLSv1_3
        self._context.load_verify_locations(config.secrets_dir / "ca.crt")
        self._context.load_cert_chain(
            config.secrets_dir / "client.crt", config.secrets_dir / "client.key"
        )

    def fetch(self, path: str, limit: int) -> bytes:
        """Return a small resource of at most `limit` bytes."""
        return b"".join(self.stream(path, limit))

    def stream(self, path: str, limit: int) -> Iterator[bytes]:
        """Yield a resource in chunks, aborting once it exceeds `limit` bytes."""
        with closing(
            http.client.HTTPSConnection(
                self._host, self._port, timeout=_TIMEOUT, context=self._context
            )
        ) as connection:
            connection.request("GET", path)
            response = connection.getresponse()
            if response.status != 200:
                raise ConnectionError(f"GET {path} returned HTTP {response.status}")
            received = 0
            while chunk := response.read(_CHUNK_SIZE):
                received += len(chunk)
                if received > limit:
                    raise UpdateRejected(f"{path} exceeds the limit of {limit} bytes")
                yield chunk
