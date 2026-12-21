"""Read rotating credentials only from the launcher's private stdin pipe."""

import json
import os
import re
import ssl
import sys
import threading
from pathlib import Path
from uuid import UUID, uuid4

from core import CONFIG_DIR
from core.configs import CONFIG
from core.exceptions.general import UniSpyException


class FrontendToken:
    def __init__(self):
        self.instance = None
        self.device = None
        self.shared = {}
        self.lock = threading.RLock()
        self.logout_requested = False
        self._token = None
        self.context = None
        self.verify = True

    def update(self, line):
        data = json.loads(line)
        instance = UUID(data["instance_id"])
        token = data["frontend_token"]
        device = UUID(data["frontend_id"])
        if (
            self.device not in (None, device)
            or data["backend_id"] != CONFIG.frontend.backend.backend_id
        ):
            raise ValueError("Grant identity changed")
        self.device = device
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

    def credentials(self, url):
        endpoint = CONFIG.frontend.backend
        if not self._token or not url.startswith(
            (endpoint.http_url + "/", endpoint.ws_url + "/")
        ):
            raise UniSpyException("Missing credentials or unexpected Backend address")
        return dict(
            frontend_id=str(self.device),
            instance_id=str(self.instance),
            frontend_token=self._token,
        )

    def local(self, stop):
        from .local_token import renew

        self.instance = uuid4()

        def refresh():
            result = renew(CONFIG.frontend.backend, self.instance, self.verify)
            self.device = UUID(result["frontend_id"])
            self._token = result["frontend_token"]
            return result["expires_in"] - 90

        delay = refresh()

        def rotate():
            try:
                wait = delay
                while not stop.wait(wait):
                    wait = refresh()
            except Exception:
                stop.set()

        threading.Thread(target=rotate, daemon=True).start()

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
        if not CONFIG.frontend.backend.secure:
            return self.local(stop)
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
                    if json.loads(line).get("action") == "sign_out":
                        self.logout_requested = True
                        break
                    self.update(line)
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                pass
            finally:
                stop.set()

        threading.Thread(target=renew, daemon=True).start()


grant = FrontendToken()
