"""GCDKey SDK frames, real UDP routing and transactional duplicate arbitration."""

import logging
import os
import socket
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from ipaddress import IPv4Address
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import delete, update
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.library.database.gcdkey import GCDKey, GCDKeySession
from backends.protocols.gamespy.gcdkey import data
from backends.protocols.gamespy.gcdkey.requests import PacketRequest
from backends.routers.gamespy.gcdkey import router
from core.configs import CONFIG
from core.contracts.gcdkey import requests
from core.contracts.gcdkey.results import Reply
from core.log_manager import LogWriter
from frontends.gamespy.library.abstractions.connections import ServerParams
from frontends.gamespy.library.network.backend_client import backend
from frontends.gamespy.protocols.gcdkey.applications.client import Client
from frontends.gamespy.protocols.gcdkey.applications.server_launcher import KeymasterUDP
from frontends.gamespy.protocols.gcdkey.contracts.requests import (
    PacketRequest as Parser,
)
from frontends.gamespy.protocols.gcdkey.contracts.requests import xcode
from frontends.gamespy.protocols.gcdkey.contracts.responses import encode

# Fixed vectors for the synthetic SDK test key, never production data.
HASH = "018723ee49ad18040af6e7d49501ab50"
AUTH = HASH + "00112233d707085e3bd0e51c010b8c04c028f37f"
PROOF = HASH + "001122331e4ea6957eb8120fd40d89a80122b0ad"


def frame(product: int = 42, skey: int | str = -1, response: str = AUTH) -> bytes:
    return xcode(
        f"\\auth\\\\pid\\{product}\\ch\\test-challenge\\resp\\{response}\\ip\\-2147483648\\skey\\{skey}\\reqproof\\1\\".encode()
    )


class WireTests(unittest.TestCase):
    def test_keepalive_and_signed_fields(self):
        for payload in (
            bytes.fromhex("3b0a0c39"),
            xcode(b"\\KA\\\0"),
            xcode(b"\\ka\\\\"),
        ):
            self.assertIsInstance(Parser.gs_parse(payload), requests.KeepAlive)
        packet = Parser.gs_parse(frame())
        self.assertIsInstance(packet, requests.Auth)
        self.assertNotIn("raw_request", packet.model_dump())
        req = PacketRequest.model_validate(
            {
                "info": {
                    "server_id": uuid4(),
                    "client_ip": "127.0.0.1",
                    "client_port": 4001,
                },
                "data": packet.model_dump(),
            }
        )
        self.assertIs(type(req.data), requests.Auth)
        assert isinstance(req.data, requests.Auth)
        self.assertEqual(
            (req.data.user_ip, req.data.session_key), (0x80000000, 0xFFFFFFFF)
        )
        reply = Reply(
            ip=IPv4Address("127.0.0.1"),
            port=4001,
            key_hash=HASH,
            session_key=req.data.session_key,
        )
        self.assertEqual(
            xcode(encode(reply)), f"\\uok\\\\cd\\{HASH}\\skey\\-1\\".encode()
        )

    def test_invalid_packets(self):
        for packet in (
            b"",
            xcode(b"\\ka"),
            xcode(b"\\unknown\\"),
            xcode(b"\\uoff\\\\skey\\3\0"),
            frame(-1),
            frame(skey=-2147483649),
            frame(skey=" 0"),
            frame(skey=1 << 32),
            xcode(b"\\auth\\\\pid\\42\\"),
            frame() + b"X" * 2048,
        ):
            with self.assertRaises(ValueError):
                Parser.gs_parse(packet)


@unittest.skipUnless(
    os.getenv("UNISPY_TEST_POSTGRES") == "1", "requires disposable PostgreSQL"
)
class KeymasterTests(unittest.TestCase):
    def setUp(self):
        self.frontend = uuid4()
        self.product = self.frontend.int & 0x7FFFFFFF
        self.now = datetime.now(UTC)
        with Session(get_engine()) as session, session.begin():
            record = GCDKey(product_id=self.product, cd_key="test-cdkey")
            session.add(record)
            session.flush()
            self.key_id = record.id
            self.assertEqual(record.key_hash, HASH)

    def tearDown(self):
        with get_engine().begin() as conn:
            conn.execute(delete(GCDKey).where(GCDKey.id == self.key_id))

    def send(self, port: int, wire: bytes, seconds=0) -> Reply | None:
        req = PacketRequest.model_validate(
            {
                "info": {
                    "server_id": self.frontend,
                    "client_ip": "127.0.0.1",
                    "client_port": port,
                },
                "data": Parser.gs_parse(wire).model_dump(),
            }
        )
        with Session(get_engine()) as session, session.begin():
            return data.process(session, req, self.now + timedelta(seconds=seconds))

    def test_invalid_unknown_and_disabled(self):
        for response, reason in (
            ("short", "Bad Response"),
            (AUTH[:-1] + "0", "Bad Response"),
            ("f" * 72, "Invalid CD Key"),
        ):
            reply = self.send(4001, frame(self.product, response=response))
            assert reply is not None
            self.assertEqual(reply.error, reason)
        with get_engine().begin() as conn:
            conn.execute(
                update(GCDKey).where(GCDKey.id == self.key_id).values(enabled=False)
            )
        reply = self.send(4001, frame(self.product))
        assert reply is not None
        self.assertEqual(reply.error, "Invalid CD Key")
        with Session(get_engine()) as session:
            self.assertIsNone(session.get(GCDKeySession, (self.key_id, self.product)))

    def test_reauth_and_disconnect(self):
        first = self.send(4001, frame(self.product))
        self.assertEqual(self.send(4001, frame(self.product)), first)
        with patch.object(data.secrets, "token_hex", return_value="c" * 32):
            check = self.send(4002, frame(self.product, 2))
        assert check is not None
        self.assertEqual(check.port, 4001)
        self.assertEqual(self.send(4002, frame(self.product, 2)), check)
        third = self.send(4003, frame(self.product, 3))
        assert third is not None
        self.assertEqual(third.error, "CD Key in use")
        self.assertIsNone(
            self.send(
                4001,
                xcode(f"\\uon\\\\skey\\{check.session_key}\\seed\\\\proof\\0".encode()),
            )
        )
        self.assertIsNone(
            self.send(4002, xcode(f"\\uoff\\\\skey\\{check.session_key}".encode()))
        )
        reply = self.send(
            4001, xcode(f"\\un\\skey\\{check.session_key}\\proof\\{PROOF}".encode())
        )
        assert reply is not None
        self.assertEqual(
            (reply.port, reply.session_key, reply.error), (4002, 2, "CD Key in use")
        )
        self.send(4002, frame(self.product, 2))
        disc = xcode(
            f"\\disc\\\\pid\\{self.product}\\cd\\{HASH.upper()}\\ip\\2147483648".encode()
        )
        self.assertIsNone(self.send(4002, disc))
        accepted = self.send(4001, disc)
        assert accepted is not None
        self.assertEqual(
            (accepted.port, accepted.session_key, accepted.error), (4002, 2, None)
        )

    def test_keepalive_timeout_and_unavailable(self):
        self.send(4001, frame(self.product))
        self.assertIsNone(self.send(4001, xcode(b"\\ka\\"), 110))
        check = self.send(4002, frame(self.product, 2), 125)
        assert check is not None
        self.assertEqual(check.port, 4001)
        promoted = self.send(
            4001, xcode(f"\\uoff\\\\skey\\{check.session_key}".encode()), 126
        )
        assert promoted is not None
        self.assertEqual((promoted.port, promoted.error), (4002, None))
        self.send(4003, frame(self.product, 3), 127)
        with Session(get_engine()) as session, session.begin():
            now = self.now + timedelta(seconds=133)
            self.assertEqual(data.expire(session, uuid4(), now), [])
            replies = data.expire(session, self.frontend, now)
            self.assertEqual(
                [(r.port, r.session_key, r.error) for r in replies], [(4003, 3, None)]
            )
            self.assertEqual(data.expire(session, self.frontend, now), [])
        reply = self.send(4004, frame(self.product, 4), 260)
        assert reply is not None
        self.assertEqual((reply.port, reply.challenge, reply.error), (4004, None, None))

    def test_concurrent_claims(self):
        barrier = Barrier(4)

        def claim(port):
            barrier.wait(timeout=5)
            response = self.send(port, frame(self.product, port))
            assert response is not None
            return response

        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(claim, range(4001, 4005)))
        self.assertEqual(sum(r.challenge is not None for r in results), 1)
        self.assertEqual(sum(r.error == "CD Key in use" for r in results), 2)
        self.assertEqual(sum(not r.error and not r.challenge for r in results), 1)

    def test_udp_and_http_route(self):
        app = FastAPI()
        app.include_router(router)
        config = CONFIG.servers["GCDKey"].model_copy(
            update={
                "server_id": self.frontend,
                "listening_address": "127.0.0.1",
                "listening_port": 0,
            }
        )
        udp = KeymasterUDP(
            ServerParams(config, Client, LogWriter(logging.getLogger("gcdtest")))
        )
        address = udp._server.server_address
        with TestClient(app) as api:

            def dispatch(url, **kwargs):
                res = api.post(
                    url.removeprefix(CONFIG.backend.http_url), json=kwargs.get("json")
                )
                return res.status_code, res.json()

            with (
                patch.object(backend, "post_json", side_effect=dispatch),
                socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as first,
                socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as second,
            ):
                first.settimeout(3)
                second.settimeout(3)
                udp.start()
                try:
                    first.sendto(frame(self.product), address)
                    self.assertEqual(
                        xcode(first.recv(512)),
                        f"\\uok\\\\cd\\{HASH}\\skey\\-1\\".encode(),
                    )
                    second.sendto(frame(self.product, 2), address)
                    challenge = xcode(first.recv(512)).decode()
                    self.assertTrue(challenge.startswith("\\ison\\\\cd\\"))
                    session_key = challenge.split("\\skey\\")[1].split("\\")[0]
                    first.sendto(
                        xcode(f"\\uoff\\\\skey\\{session_key}".encode()), address
                    )
                    self.assertEqual(
                        xcode(second.recv(512)),
                        f"\\uok\\\\cd\\{HASH}\\skey\\2\\".encode(),
                    )
                    # A silent owner must be replaced without any further datagram.
                    with patch.object(data, "PROOF_TTL", timedelta(milliseconds=25)):
                        first.sendto(frame(self.product, 3), address)
                        self.assertTrue(xcode(second.recv(512)).startswith(b"\\ison\\"))
                        self.assertEqual(
                            xcode(first.recv(512)),
                            f"\\uok\\\\cd\\{HASH}\\skey\\3\\".encode(),
                        )
                finally:
                    udp.stop()
