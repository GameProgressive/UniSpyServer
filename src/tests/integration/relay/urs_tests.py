import socket
import unittest
from contextlib import closing
from unittest.mock import patch

import httpx
from sqlalchemy.orm import Session

import core.contracts.base as core
from backends.library.database.engine import get_engine
from backends.services.relay import allocate, leases
from core.configs import CONFIG
from core.contracts.relay import CreateRelay, address
from core.settings import runtime_options
from frontends.relay.applications.server_launcher import (
    Service,
)


def execute(owner, command):
    with Session(get_engine()) as session, session.begin():
        return leases.execute(owner, command, session)


class RelayFixture(unittest.TestCase):
    max_sessions = 1

    def setUp(self):
        self.enterContext(
            patch.dict(
                runtime_options,
                UNISPY_URS_API_TOKEN="a" * 32,
                UNISPY_URS_BIND_IP="127.0.0.1",
                UNISPY_URS_MAX_SESSIONS=str(self.max_sessions),
                UNISPY_URS_MAX_PACKET_SIZE="20",
            )
        )
        from fastapi.testclient import TestClient

        from backends.routers.home import app
        from frontends.relay import leases

        self.enterContext(
            patch.object(leases, "control_client", return_value=TestClient(app))
        )
        with patch.object(CONFIG.servers["URS"], "listening_port", 0):
            service = Service()
        self.addCleanup(service.stop)
        service.start()
        self.info = core.ClientInfo(
            server_id=service.config.server_id,
            client_ip="127.0.0.1",
            client_port=service.config.listening_port,
        )
        base = f"http://127.0.0.1:{service.config.listening_port}"
        runtime_options["UNISPY_URS_API_URL"] = base
        self.http = self.enterContext(
            httpx.Client(
                base_url=base,
                headers={"Authorization": "Bearer " + "a" * 32},
                trust_env=False,
            )
        )
        self.a, self.b, self.c = [
            self.enterContext(closing(socket.socket(socket.AF_INET, socket.SOCK_DGRAM)))
            for _ in range(3)
        ]
        for sock in self.a, self.b, self.c:
            sock.settimeout(0.2)
            sock.bind(("127.0.0.1", 0))
        self.members = [
            f"127.0.0.1:{sock.getsockname()[1]}" for sock in (self.a, self.b)
        ]


class SharedRelayTests(RelayFixture):
    max_sessions = 2

    def test_protocol_scoped_rooms(self):
        destinations = []
        for protocol in ("ea", "dwc"):
            req = CreateRelay(
                kind="room", protocol=protocol, label="lobby", reuse_label=True
            )
            allocation = allocate(self.info, req)
            assert allocation
            reply = self.http.post("/v1/sessions", json=req.model_dump())
            self.assertEqual(reply.status_code, 201)
            data = reply.json()
            self.assertEqual(data["protocol"], protocol)
            dest = address(data["relay_addr"])
            self.assertEqual(allocation[1:], dest)
            self.assertNotIn(dest, destinations)
            destinations.append(dest)
            uri = "/v1/sessions/" + data["session_id"] + "/participants"
            second = (
                self.members[1]
                if protocol == "ea"
                else "127.0.0.1:" + str(self.c.getsockname()[1])
            )
            for endpoint in (self.members[0], second):
                self.assertEqual(
                    self.http.post(uri, json={"participant": endpoint}).status_code, 200
                )

        self.a.sendto(b"one", destinations[0])
        self.a.sendto(b"two", destinations[1])
        self.assertEqual(self.b.recvfrom(64), (b"one", destinations[0]))
        self.assertEqual(self.c.recvfrom(64), (b"two", destinations[1]))
        with self.assertRaises(TimeoutError):
            self.b.recv(64)
        with self.assertRaises(TimeoutError):
            self.c.recv(64)

    def test_generic_pair_accepts_only_the_original_endpoints(self):
        req = CreateRelay(kind="pair", protocol="ea", participants=self.members[:2])
        result = allocate(self.info, req)
        assert result
        dest = result[1:]
        self.a.sendto(b"ready", dest)
        self.c.sendto(b"outsider", dest)
        self.b.sendto(b"plain UDP", dest)
        self.assertEqual(self.a.recvfrom(64), (b"plain UDP", dest))
        self.a.sendto(b"reply", dest)
        self.assertEqual(self.b.recvfrom(64), (b"reply", dest))
        with self.assertRaises(TimeoutError):
            self.c.recv(64)

    def test_authorize_path_alias(self):
        from fastapi.testclient import TestClient
        from backends.routers.home import app

        client = TestClient(app)
        self.addCleanup(client.close)
        body = {
            "info": self.info.model_dump(mode="json"),
            "data": {
                "session": 100,
                "certificate_hash": "c" * 64,
                "peers": [
                    dict(
                        ip="127.0.0.1",
                        port=4000 + i,
                        generation=str(i) * 32,
                        identity=str(i) * 64,
                        ready=True,
                        consent=True,
                    )
                    for i in (1, 2)
                ],
            },
        }
        with patch.dict(
            runtime_options,
            UNISPY_NATNEG_MODE="auto",
            UNISPY_RELAY_SIGNING_KEY="x" * 32,
        ):
            old = client.post("/GameSpy/Relay/AuthorizePath", json=body)
            new = client.post("/Relay/AuthorizePath", json=body)
            self.assertEqual(new.status_code, 200)
            self.assertEqual(len(new.json()["result"]["grant"]), 64)
            self.assertEqual(old.json(), new.json())

    def test_legacy_lease_alias(self):
        from fastapi.testclient import TestClient

        from backends.routers.home import app

        body = {
            "info": self.info.model_dump(mode="json"),
            "data": {"action": "renew", "sessions": ["0" * 32]},
        }
        client = TestClient(app)
        self.addCleanup(client.close)
        legacy = client.post("/GameSpy/Relay/Lease", json=body)
        current = client.post("/Relay/Lease", json=body)
        self.assertEqual(legacy.status_code, 200)
        self.assertEqual(legacy.json(), current.json())


class RelayTests(RelayFixture):
    def test_control_and_packets(self):
        self.assertEqual(
            self.http.get("/v1/node", headers={"authorization": "invalid"}).status_code,
            401,
        )
        self.assertEqual(
            self.http.post(
                "/v1/sessions", json={"kind": "natneg", "participants": ["224.1.2.3:4"]}
            ).status_code,
            400,
        )
        req = CreateRelay(
            kind="peerchat", label="test", reuse_label=True, max_participants=2
        )
        result = allocate(self.info, req)
        assert result
        data = self.http.post("/v1/sessions", json=req.model_dump()).json()
        self.assertEqual(result[0], data["relay_key"])
        self.assertEqual(
            self.http.get("/v1/cluster/nodes").json()[0]["active_sessions"], 1
        )
        self.assertEqual(
            self.http.post("/v1/sessions", json={"kind": "peerchat"}).status_code, 503
        )
        uri = "/v1/sessions/" + data["session_id"]
        for member in self.members:
            self.assertEqual(
                self.http.post(
                    uri + "/participants", json={"participant": member}
                ).status_code,
                200,
            )
        self.assertEqual(
            self.http.post(
                uri + "/participants", json={"participant": "127.0.0.1:555"}
            ).status_code,
            400,
        )
        self.assertEqual(self.http.get(uri).json()["participant_count"], 2)
        dest = address(data["relay_addr"])
        self.c.sendto(b"outsider", dest)
        self.a.sendto(b"*" * 21, dest)
        self.a.sendto(b"hello", dest)
        self.assertEqual(self.b.recvfrom(64), (b"hello", dest))
        from frontends.relay.applications.participant import (
            Client,
        )

        session_prefix = data["session_id"] + "/"
        self.assertEqual(sum(key.startswith(session_prefix) for key in Client.pool), 2)
        self.assertEqual(self.http.delete(uri).status_code, 204)
        self.assertFalse(any(key.startswith(session_prefix) for key in Client.pool))
        self.assertEqual(self.http.get(uri).status_code, 404)

    def test_nat_admission_remap_conflict_and_timeout(self):
        request = CreateRelay(
            kind="natneg",
            label="natneg:deadbeef",
            participants=self.members,
            reuse_label=True,
            ttl_secs=1,
        )
        data = self.http.post("/v1/sessions", json=request.model_dump()).json()
        uri = "/v1/sessions/" + data["session_id"]
        dest = address(data["relay_addr"])
        self.assertIsNone(
            allocate(
                self.info, request.model_copy(update={"participants": self.members[:1]})
            )
        )
        ping = b"\xfd\xfc\x1efj\xb2\x03\x07\xde\xad\xbe\xef" + bytes(8)
        self.a.sendto(ping, dest)
        with self.assertRaises(TimeoutError):
            self.b.recv(64)
        self.b.sendto(ping[:8] + bytes(12), dest)
        with self.assertRaises(TimeoutError):
            self.a.recv(64)
        self.c.sendto(ping, dest)
        self.assertEqual(self.a.recv(64), ping)
        self.a.sendto(b"reply", dest)
        self.assertEqual(self.c.recv(64), b"reply")
        with patch(
            "frontends.relay.node.monotonic",
            return_value=float("inf"),
        ):
            self.assertEqual(self.http.get(uri).status_code, 404)

    def test_active_room_renews_then_expires_on_backend_outage(self):
        from time import monotonic, sleep

        from frontends.relay.leases import LeaseClient

        data = self.http.post(
            "/v1/sessions", json={"kind": "peerchat", "ttl_secs": 1}
        ).json()
        uri = "/v1/sessions/" + data["session_id"]
        for member in self.members:
            self.assertEqual(
                self.http.post(
                    uri + "/participants", json={"participant": member}
                ).status_code,
                200,
            )
        dest = address(data["relay_addr"])
        deadline = monotonic() + 1.35
        while monotonic() < deadline:
            self.a.sendto(b"active", dest)
            self.assertEqual(self.b.recv(64), b"active")
            sleep(0.1)
        with patch.object(LeaseClient, "send", side_effect=OSError("offline")):
            deadline = monotonic() + 1.25
            while monotonic() < deadline:
                self.a.sendto(b"active", dest)
                sleep(0.1)
            self.assertEqual(self.http.get(uri).status_code, 404)

    def test_local_pair_enforces_backend_budget_and_revocation(self):
        from time import monotonic, sleep
        from unittest.mock import Mock

        from core.contracts.relay_requests import LeaseCommand
        from frontends.gamespy.protocols.nat_negotiation.applications.relay import (
            RelayPorts,
        )

        sock = self.enterContext(
            closing(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
        )
        sock.bind(("127.0.0.1", 0))
        ports = RelayPorts(Mock(socket=sock), range(1))
        self.addCleanup(ports.close)
        config = CONFIG.servers["NatNegotiation"].model_copy(
            update={
                "listening_address": "127.0.0.1",
                "listening_port": sock.getsockname()[1],
            }
        )
        ports.leases.bind(config)
        ports.renewals.start()
        a, b = self.a.getsockname(), self.b.getsockname()
        with patch.dict(runtime_options, UNISPY_URS_SESSION_BYTES_PER_SEC="16"):
            self.assertEqual(ports.reserve(7, (a, b)), sock.getsockname()[1])
        room = ports.rooms[7]
        ports.deliver(sock, a, b"ping", 7)
        ports.deliver(sock, b, b"ping", 7)
        self.assertEqual(self.a.recv(64), b"ping")
        ports.deliver(sock, a, b"x" * 17, None)
        with self.assertRaises(TimeoutError):
            self.b.recv(64)
        execute(config.server_id, LeaseCommand(action="close", sessions=[room.id]))
        with ports.lock:
            room.refresh_at = 0
        deadline = monotonic() + 2
        while ports.sessions and monotonic() < deadline:
            sleep(0.05)
        self.assertFalse(ports.routes)
        self.assertEqual(ports.reserve(8, (a, b)), sock.getsockname()[1])
