"""Deployment identity. Only the Backend communicates with UniSpyNet."""

import os
import time
import threading
from uuid import UUID, uuid4

import httpx
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from backends.library.database.identity import BackendIdentity
from core import CONFIG_DIR
from core.configs import CONFIG
from backends.library.database.engine import get_engine


class UniSpyNetAuthentication:
    def __init__(self):
        self.instance = uuid4()
        self.lock = threading.Lock()
        self.deadline = 0
        self.token = None

    def post(self, path, payload, token=None):
        cfg = CONFIG.backend.authentication
        response = httpx.post(
            cfg.origin.rstrip("/") + "/api/v1/" + path,
            headers={"Authorization": "Bearer " + token} if token else {},
            json=payload,
            timeout=cfg.timeout,
            trust_env=False,
            follow_redirects=False,
        )
        response.raise_for_status()
        return response.json()

    def refresh(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives.serialization import (
            Encoding,
            PublicFormat,
            PrivateFormat,
            NoEncryption,
        )

        with self.lock:
            if self.deadline > time.monotonic():
                return self.token
            path = CONFIG_DIR.parent / "credentials/common/backend.ed25519"
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            if not path.exists():
                raw = Ed25519PrivateKey.generate().private_bytes(
                    Encoding.Raw, PrivateFormat.Raw, NoEncryption()
                )
                temp = path.with_suffix("." + str(uuid4()))
                with os.fdopen(
                    os.open(temp, os.O_EXCL | os.O_CREAT | os.O_WRONLY, 0o600), "wb"
                ) as out:
                    out.write(raw)
                try:
                    os.link(temp, path)
                except FileExistsError:
                    pass
                finally:
                    temp.unlink()
            key = Ed25519PrivateKey.from_private_bytes(path.read_bytes())
            body = dict(
                public_key=key.public_key()
                .public_bytes(Encoding.Raw, PublicFormat.Raw)
                .hex(),
                instance_id=str(self.instance),
            )
            nonce = self.post("backends/challenge", body)["nonce"]
            signature = key.sign(
                f"unispy-backend:{self.instance}:{nonce}".encode()
            ).hex()
            issued = self.post(
                "backends/token", dict(body, nonce=nonce, signature=signature)
            )
            self.id = persist("unispynet", UUID(issued["backend_id"]))
            self.token = issued["backend_token"]
            self.deadline = time.monotonic() + min(300, issued["expires_in"] - 60)
            return self.token

    def sessions(self, ids, close=False):
        return self.post(
            "backends/sessions",
            dict(ids=[str(i) for i in ids], close=close),
            self.refresh(),
        )


class LocalAuthentication:
    def __init__(self):
        self.instance = uuid4()

    def refresh(self):
        self.id = persist("local", uuid4())


def persist(mode, identity):
    with Session(get_engine()) as db, db.begin():
        statement = insert(BackendIdentity).values(mode=mode, id=identity)
        actual = db.scalar(
            statement.on_conflict_do_update(
                index_elements=[BackendIdentity.mode], set_={"mode": mode}
            ).returning(BackendIdentity.id)
        )
        if mode != "local" and actual != identity:
            raise ValueError("Deployment identity changed")
        return actual


provider: LocalAuthentication | UniSpyNetAuthentication


def initialize():
    global provider
    provider = (
        UniSpyNetAuthentication()
        if CONFIG.backend.authentication.mode == "unispynet"
        else LocalAuthentication()
    )
    provider.refresh()
