"""Serve HTTP locally or terminate TLS for authenticated deployments."""

import ssl
import sys
from http.client import HTTPConnection, HTTPSConnection

import uvicorn

from core import CONFIG_DIR
from core.configs import CONFIG

CERT = CONFIG_DIR.parent / "credentials/common/backend.crt"
KEY = CERT.with_suffix(".key")


def ready(secure):
    connection: HTTPConnection
    if secure:
        # Probe only loopback with the exact deployed leaf as trust anchor.
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.load_verify_locations(cafile=str(CERT))
        context.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN
        context.check_hostname = False
        connection = HTTPSConnection("127.0.0.1", 8080, context=context, timeout=2)
    else:
        connection = HTTPConnection("127.0.0.1", 8080, timeout=2)
    try:
        connection.request(
            "POST",
            "/health/ready",
            '{"info":{"server_id":"00000000-0000-4000-8000-000000000001","client_ip":"127.0.0.1","client_port":8080},"data":{}}',
            {"Content-Type": "application/json"},
        )
        return connection.getresponse().status == 200
    finally:
        connection.close()


def main():
    secure = CONFIG.backend.authentication.mode == "unispynet"
    if sys.argv[1:] == ["--ready"]:
        raise SystemExit(0 if ready(secure) else 1)
    uvicorn.run(
        "backends.routers.home:app",
        host="0.0.0.0",
        port=8080,
        proxy_headers=False,
        ssl_certfile=str(CERT) if secure else None,
        ssl_keyfile=str(KEY) if secure else None,
    )


if __name__ == "__main__":
    main()
