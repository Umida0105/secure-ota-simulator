"""OTA server: publishes the signed manifest and firmware packages.

The server never signs anything and holds no keys. It must only be reachable
through the mTLS gateway, which sets the X-Client-CN header.
"""

import json
import os
import re
import shutil
import signal
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PACKAGES_DIR = Path(os.environ.get("PACKAGES_DIR", "/srv/packages"))
PORT = int(os.environ.get("PORT", "8080"))

PACKAGES_PREFIX = "/api/v1/packages/"
# The strict file name pattern also rules out path traversal.
PACKAGE_NAME = re.compile(r"firmware-v\d+\.\d+\.\d+\.tar\.gz", re.ASCII)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "ota-server"
    sys_version = ""
    timeout = 30

    def do_GET(self) -> None:
        if self.path == "/health":
            self._send_json(HTTPStatus.OK, {"status": "ok"})
        elif self.path == "/api/v1/manifest":
            self._send_file("manifest.json", "application/json")
        elif self.path == "/api/v1/manifest.sig":
            self._send_file("manifest.sig", "application/octet-stream")
        elif self.path.startswith(PACKAGES_PREFIX):
            name = self.path.removeprefix(PACKAGES_PREFIX)
            if PACKAGE_NAME.fullmatch(name):
                self._send_file(name, "application/gzip")
            else:
                self._send_not_found()
        else:
            self._send_not_found()

    def _send_file(self, name: str, content_type: str) -> None:
        try:
            file = (PACKAGES_DIR / name).open("rb")
        except FileNotFoundError:
            self._send_not_found()
            return
        with file:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(os.fstat(file.fileno()).st_size))
            self.end_headers()
            shutil.copyfileobj(file, self.wfile)

    def _send_not_found(self) -> None:
        self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})

    def _send_json(self, status: HTTPStatus, body: dict[str, str]) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_request(self, code="-", size="-") -> None:
        # Malformed requests can be logged before the path and headers are set.
        if getattr(self, "path", None) == "/health":
            return
        headers = getattr(self, "headers", None)
        client = headers.get("X-Client-CN", "-") if headers else "-"
        status = code.value if isinstance(code, HTTPStatus) else code
        print(f"client={client!r} request={self.requestline!r} status={status}")


def main() -> None:
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    print(f"Serving {PACKAGES_DIR} on port {PORT}")
    ThreadingHTTPServer(("", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
