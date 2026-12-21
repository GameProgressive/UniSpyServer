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
        self.key = None
        self.instance = None
        self.device = None
        from .players import PlayerContext

        self.personal = PlayerContext()
        self.logout_requested = False
        self._token = None
        self.context = None
        self.verify = True

    def update(self, line):
        data = json.loads(line)
        instance = UUID(data["instance_id"])
        token = data["frontend_token"]
        device = UUID(data["frontend_id"])
        if self.device not in (None, device):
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

    def proof(self, url, token, **options):
        from .device_proof import sign

        return sign(self.key, url, token=token, **options)

    def sign_exchange(self, request):
        from .device_proof import sign
        from urllib.parse import urlsplit

        url = request["url"]
        parsed = urlsplit(url)
        if (
            parsed.path != "/api/v1/auth/frontend-token"
            or parsed.query
            or parsed.fragment
            or not parsed.hostname
            or parsed.username
            or (
                parsed.scheme != "https"
                and not (
                    parsed.scheme == "http"
                    and parsed.hostname in ("localhost", "127.0.0.1", "::1")
                )
            )
        ):
            raise ValueError("Invalid token endpoint")
        instance = UUID(request["instance_id"])
        device = UUID(request["frontend_id"])
        if self.instance not in (None, instance) or self.device not in (None, device):
            raise ValueError("Launch changed")
        self.instance, self.device = instance, device
        proof = sign(self.key, url, instance_id=str(instance), frontend_id=str(device))
        print("UNISPY_PROOF " + proof, flush=True)

    def bind(self):
        import requests

        root = CONFIG.frontend.backend.http_url
        with requests.Session() as session:
            session.trust_env = False

            def send(path, nonce=None):
                url = root + path
                info = self.credentials(url)
                info["dpop_proof"] = self.proof(
                    url, info["frontend_token"], nonce=nonce
                )
                if nonce:
                    info["nonce"] = nonce
                response = session.post(
                    url,
                    json={"info": info},
                    verify=self.verify,
                    timeout=10,
                    allow_redirects=False,
                )
                if response.status_code != 200:
                    raise ValueError("Cluster binding rejected")
                return response.json()

            for attempt in range(2):
                try:
                    challenge = send("/identity/challenge")
                    send("/identity/bind", challenge["nonce"])
                    return
                except requests.exceptions.Timeout:
                    if attempt:
                        raise

    def local(self, stop):
        from .local_token import renew

        self.instance = uuid4()

        def refresh():
            result = renew(
                CONFIG.frontend.backend,
                self.instance,
                self.verify,
                shared=CONFIG.frontend.deployment == "shared",
            )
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

    def hosted(self, stop):
        from .device_proof import load_device_key, sign
        from urllib.parse import urlsplit
        import requests

        origin = CONFIG.frontend.service_origin.rstrip("/")
        parsed = urlsplit(origin)
        if (
            not parsed.hostname
            or parsed.scheme != "https"
            or parsed.username is not None
            or origin != "https://" + parsed.netloc
        ):
            raise ValueError("Shared requires an HTTPS service_origin")
        url = origin + "/api/v1/auth/shared-frontend-token"
        self.key = load_device_key(Path.home() / ".unispy" / "service")
        self.instance = uuid4()

        def refresh():
            fields = dict(instance_id=str(self.instance))
            with requests.Session() as session:
                session.trust_env = False
                response = session.post(
                    url,
                    json=dict(fields, dpop_proof=sign(self.key, url, **fields)),
                    timeout=10,
                    allow_redirects=False,
                )
                if response.status_code != 200:
                    raise RuntimeError("Shared Frontend authorization failed")
                result = response.json()
            if result["token_type"] != "DPoP":
                raise ValueError("Unexpected service grant")
            self.update(
                json.dumps(
                    dict(
                        fields,
                        frontend_id=result["frontend_id"],
                        frontend_token=result["access_token"],
                    )
                )
            )
            return max(1, result["expires_in"] - 90)

        delay = refresh()
        self.bind()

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
        if CONFIG.frontend.deployment == "shared":
            return self.hosted(stop)
        if sys.stdin is None or sys.stdin.isatty():
            raise RuntimeError("Start the authenticated frontend through UniSpyClient")
        lines = self._lines()
        try:
            from .device_proof import load_device_key

            self.key = load_device_key(Path.home() / ".unispy" / "identity")
            self.sign_exchange(json.loads(next(lines)))
            self.update(next(lines))
            self.bind()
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
                    command = json.loads(line)
                    if command.get("action") == "sign_proof":
                        self.sign_exchange(command)
                        continue
                    if command.get("action") == "sign_out":
                        self.logout_requested = True
                        break
                    self.update(line)
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                pass
            finally:
                stop.set()

        threading.Thread(target=renew, daemon=True).start()


grant = FrontendToken()
