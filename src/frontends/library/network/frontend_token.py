"""Read rotating credentials only from the launcher's private stdin pipe."""

import json
import os
import re
import ssl
import sys
import threading
from pathlib import Path
from uuid import UUID

from core import CONFIG_DIR
from core.configs import CONFIG
from core.exceptions.general import UniSpyException


class FrontendToken:
    def __init__(self):
        self.instance = None
        self._token = None
        self.context = None
        self.verify = True

    def update(self, line):
        data = json.loads(line)
        instance = UUID(data["instance_id"])
        token = data["access_token"]
        if (
            not instance.int
            or self.instance not in (None, instance)
            or not re.fullmatch(
                r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", token
            )
        ):
            raise ValueError("Invalid frontend grant")
        self.instance = instance
        self._token = token

    def headers(self, url, existing=None):
        headers = dict(existing or {})
        if not CONFIG.client or not CONFIG.frontend.backend.secure:
            return headers
        endpoint = CONFIG.frontend.backend
        if not self._token or not url.startswith(
            (endpoint.http_url + "/", endpoint.ws_url + "/")
        ):
            raise UniSpyException(
                "Missing frontend token or unexpected backend address"
            )
        name = (
            "X-UniSpy-Frontend"
            if any(k.lower() == "authorization" for k in headers)
            else "Authorization"
        )
        headers[name] = "Bearer " + self._token
        return headers

    def _lines(self):
        pending = b""
        while chunk := os.read(sys.stdin.fileno(), 4096):
            pending += chunk
            while b"\n" in pending:
                line, pending = pending.split(b"\n", 1)
                if len(line) > 16384:
                    raise ValueError
                yield line
            if len(pending) > 16384:
                raise ValueError

    def configure(self):
        endpoint = CONFIG.frontend.backend
        if endpoint.ca_file:
            self.verify = str((CONFIG_DIR / Path(endpoint.ca_file)).resolve())
        self.context = ssl.create_default_context(
            cafile=self.verify if isinstance(self.verify, str) else None
        )

    def start(self, stop):
        self.configure()
        if sys.stdin is None or sys.stdin.isatty():
            raise RuntimeError("Start the authenticated frontend through UniSpyClient")
        lines = self._lines()
        try:
            self.update(next(lines))
        except (
            StopIteration,
            OSError,
            ValueError,
            KeyError,
            TypeError,
            AttributeError,
        ):
            raise RuntimeError("Invalid frontend credentials") from None

        def renew():
            try:
                for line in lines:
                    self.update(line)
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                pass
            finally:
                stop.set()

        threading.Thread(target=renew, daemon=True).start()


grant = FrontendToken()
