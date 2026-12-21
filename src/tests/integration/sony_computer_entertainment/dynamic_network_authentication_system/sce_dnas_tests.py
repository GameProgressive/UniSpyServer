"""Local DNAS title administration, catalog and challenge crypto."""

import json
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import sqlalchemy as sa
from cryptography.hazmat.decrepit.ciphers.algorithms import TripleDES
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers import Cipher, modes
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.library.database.protocols.sony_computer_entertainment import (
    SceDnasSessions,
    SceDnasTitles,
)
from backends.protocols.sony_computer_entertainment.dynamic_network_authentication_system import (
    catalog,
)
from backends.protocols.sony_computer_entertainment.dynamic_network_authentication_system.handlers import (
    DNASHandler,
)
from backends.protocols.sony_computer_entertainment.dynamic_network_authentication_system.requests import (
    DNASRequest,
)
from core.contracts.gateway import Request
from core.settings import runtime_options
from frontends.sony_computer_entertainment.protocols.dynamic_network_authentication_system.contracts import (
    keys,
)
from tests.integration.support.protocol_helpers import in_session

handle = in_session(DNASHandler, DNASRequest)


TITLE = b"TEST0001"
ADMIN = "/dnas/titles"
AUTH = {"authorization": "Bearer unit-test"}
CONNECT = "/us-gw/v2.5_i-connect"
OTHERS = "/us-gw/v2.5_others"


def _connect_body() -> bytes:
    data = bytearray(0x134)
    data[:4] = b"\x01\x18\0\0"
    data[0x2C:0x34] = TITLE
    data[0x110:0x130] = bytes(range(32))
    return bytes(data)


class DnasTransportTests(unittest.TestCase):
    def test_unknown_or_unauthorized(self):
        from unittest.mock import Mock

        from frontends.tests.support.replay import adapted

        post = Mock()
        result = adapted(
            "DNAS", Request(method="POST", path=CONNECT, body=bytes(65537)), post
        )
        self.assertEqual(result.status, 413)
        post.assert_not_called()
        with Session() as db:
            for request, status in (
                (Request(method="GET", path=ADMIN), 403),
                (Request(method="POST", path="/bad"), 404),
                (Request(method="GET", path=OTHERS), 405),
            ):
                self.assertEqual(handle(db, request).status, status)


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "requires disposable PostgreSQL"
)
class DnasTests(unittest.TestCase):
    def load_catalog(self):
        from frontends.sony_computer_entertainment.protocols.dynamic_network_authentication_system.contracts.publication import (
            prepare,
        )

        prepared = self.root / "prepared.json"
        prepared.write_text(prepare(self.root).model_dump_json())
        return catalog.load(self.db, prepared)

    def setUp(self):
        self.db = self.enterContext(Session(get_engine()))
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.seed = self.root / "seed"
        self.seed.write_bytes(b"synthetic-local-seed".ljust(32, b"\0"))
        self.material = self.root / "material"
        self.material.write_text(
            json.dumps(
                {
                    "envelope_key": bytes(range(24)).hex(),
                    "envelope_iv": bytes(range(8)).hex(),
                    "session_key": bytes(range(8, 16)).hex(),
                    "session_block": bytes(range(32)).hex(),
                    "short_tail": bytes(range(32, 64)).hex(),
                }
            )
        )
        self.enterContext(
            patch.dict(
                runtime_options,
                UNISPY_SCE_DNAS_ADMIN_TOKEN="unit-test",
                UNISPY_SCE_DNAS_MASTER_SEED_FILE=str(self.seed),
                UNISPY_SCE_DNAS_MATERIAL_FILE=str(self.material),
            )
        )
        (self.root / "error-response.bin").write_bytes(b"error")
        self.load_catalog()

    def register(self, **values: str):
        body = json.dumps(
            {"name": "Test", "title_id": TITLE.hex(), "token_prefix": "T", **values}
        ).encode()
        return handle(
            self.db, Request(method="POST", headers=AUTH, path=ADMIN, body=body)
        )

    def test_catalog(self):
        folder = self.root / "us" / "others"
        folder.mkdir(parents=True)
        path = folder / f"{TITLE.hex()}_00000100.bin"
        path.write_bytes(b"entry")
        self.assertEqual(self.load_catalog(), 1)
        body = b"\0\0\x01\0".ljust(0x1B, b"\0") + TITLE
        out = handle(self.db, Request(method="POST", path=OTHERS, body=body))
        self.assertEqual(out.headers["content-type"], "image/gif")
        self.assertEqual(out.body, b"entry")
        self.assertEqual(
            handle(
                self.db, Request(method="POST", path="/eu-gw/v2.5_others", body=body)
            ).body,
            b"error",
        )
        folder = self.root / "us" / "connect"
        folder.mkdir()
        path = folder / f"{TITLE.hex()}_01180000.bin"
        path.write_bytes(bytes(327))
        with self.assertRaises(ValueError):
            self.load_catalog()
        path.write_bytes(bytes(328) + b"tail")
        self.assertEqual(self.load_catalog(), 2)
        template = handle(
            self.db, Request(method="POST", path=CONNECT, body=_connect_body())
        ).body
        self.assertEqual(template[:40], bytes(40))
        self.assertNotEqual(template[40:328], bytes(288))
        self.assertEqual(template[328:], b"tail")

    def test_enrollment_challenge_and_expiry(self):
        self.assertEqual(self.register().status, 200)
        self.assertEqual(self.register(name="").status, 400)
        self.assertEqual(
            self.register(key_ref="explicit", private_pem="invalid").status, 400
        )
        body = _connect_body()
        out = handle(self.db, Request(method="POST", path=CONNECT, body=body))
        self.assertEqual(len(out.body), 328)
        self.assertEqual(out.body[:36], b"\x01\x18\0\x05" + bytes(range(32)))
        cipher = Cipher(
            TripleDES(bytes(range(24))), modes.CBC(bytes(range(8)))
        ).decryptor()
        decoded = cipher.update(out.body[40:0x120]) + cipher.finalize()
        public = keys.resolve(TITLE.hex(), None).public_key()
        payload = public.recover_data_from_signature(
            decoded[32:160], padding.PKCS1v15(), None
        )
        token = b"T" + sha256(body).hexdigest()[:7].encode()
        self.assertEqual(payload, token.ljust(117, b"\0"))
        query = Request(
            method="POST",
            path=OTHERS,
            body=(b"\x01\x18\x80\x01".ljust(56, b"\0") + token).ljust(184, b"\0"),
        )
        follow = handle(self.db, query)
        self.assertEqual(len(follow.body), 170)
        self.assertEqual(follow.body[:36], b"\x01\x18\x80\x06" + bytes(range(32)))
        self.assertEqual(
            handle(self.db, query.model_copy(update={"client_ip": "127.0.0.2"})).body,
            b"error",
        )
        short = b"\x01\x08\x80\x08" + bytes(range(32))
        self.assertEqual(
            handle(self.db, query.model_copy(update={"body": short})).body[-32:],
            bytes(range(32, 64)),
        )
        self.db.execute(
            sa.update(SceDnasSessions)
            .values({"expires_at": sa.func.now()})
            .execution_options(synchronize_session=False)
        )
        self.assertEqual(handle(self.db, query).body, b"error")

    def test_explicit_key_sealed_and_redacted(self):
        key = rsa.generate_private_key(65537, 1024)
        pem = key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        create = self.register(key_ref="explicit", private_pem=pem.decode())
        self.assertEqual(json.loads(create.body)["key_ref"], TITLE.hex())
        self.assertNotIn(b"PRIVATE", create.body)
        listed = handle(self.db, Request(method="GET", path=ADMIN, headers=AUTH))
        self.assertEqual(json.loads(listed.body), [json.loads(create.body)])
        sealed = bytes(
            self.db.execute(
                sa.select(SceDnasTitles.sealed_key).select_from(SceDnasTitles)
            ).scalar_one()
        )
        self.assertNotIn(b"PRIVATE", sealed)
        self.assertEqual(
            keys.resolve(TITLE.hex(), sealed).public_key(), key.public_key()
        )
        remove = Request(method="DELETE", path=ADMIN + "/" + TITLE.hex(), headers=AUTH)
        self.assertEqual(handle(self.db, remove).status, 204)
        self.assertEqual(handle(self.db, remove).status, 404)

    def test_title_replacement_invalidates_followup_and_missing_configuration_fails_closed(
        self,
    ):
        self.assertEqual(self.register().status, 200)
        body = _connect_body()
        request = Request(method="POST", path=CONNECT, body=body)
        self.assertEqual(len(handle(self.db, request).body), 328)
        self.assertEqual(self.register(name="New").status, 200)
        short = Request(
            method="POST", path=OTHERS, body=b"\x01\x08\x00\x01" + bytes(range(32))
        )
        self.assertEqual(handle(self.db, short).body, b"error")
        self.material.write_text('{"envelope_key": "invalid-secret"}')
        out = handle(self.db, request)
        self.assertEqual(out.status, 503)
        self.assertNotIn(b"secret", out.body)
        self.assertEqual(
            self.db.scalar(
                sa.select(sa.func.count())
                .select_from(SceDnasSessions)
                .where(SceDnasSessions.title_id == sa.bindparam("id")),
                {"id": TITLE.hex()},
            ),
            0,
        )
