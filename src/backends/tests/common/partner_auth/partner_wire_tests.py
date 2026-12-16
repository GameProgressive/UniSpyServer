"""Ed25519 resolver conformance vectors and an independent HTTP boundary."""

from core.settings import runtime_options
import base64
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import Mock, patch

from pydantic import ValidationError

from backends.services.partner_auth import wire
from core.contracts.partner_auth import ResolveRequest, ResolveResponse


class WireTests(unittest.TestCase):
    def setUp(self):
        self.signing = wire.SigningKey(" Test-Key ", bytes(range(32)).hex())
        self.public = wire.PublicKey("test-key", self.signing.public_key_base64())
        self.request = ResolveRequest(
            authtoken="opaque", nonce="nonce", partnerid=0, namespaceid=1
        )
        self.response = ResolveResponse(
            nonce=self.request.nonce,
            token_hash=wire.opaque_token_hash(self.request.authtoken),
            partnerid=11,
            namespaceid=16,
            partner_account_key="private-account",
            nick="skater",
            email="profile@nds",
            partner_challenge="private-challenge",
            expires_at=int(time.time()) + 60,
        )

    def test_reference_vector_and_request_redaction(self):
        # Independent OpenSSL Ed25519 signature for the Rust SDK test body and seed.
        with patch.object(wire.time, "time_ns", return_value=100_000_000_000):
            body = self.request.model_dump_json(exclude_none=True).encode()
            headers = self.signing.sign(b"partner-auth.resolve.request.v1", body)
            self.assertEqual(
                body,
                b'{"authtoken":"opaque","nonce":"nonce","partnerid":0,"namespaceid":1}',
            )
            self.assertEqual(
                headers[wire.SIGNATURE_HEADER],
                "rzn_Ia8M3MG1QJ-pmLF6l55ez7zYsxNqs-Oc0FYz1Db_2b8eh9YDZ2ypypsS6EjhgDG91D8aYECE2fZJ96R9AA",
            )
            self.assertEqual(headers[wire.KEY_ID_HEADER], "test-key")
            self.assertEqual(headers[wire.TIMESTAMP_HEADER], "100")
        self.assertNotIn("opaque", repr(self.request))
        for fragment in ("private-", "profile@nds", "skater", self.response.token_hash):
            self.assertNotIn(fragment, repr(self.response))
        with self.assertRaises(ValidationError) as error:
            ResolveRequest(authtoken="secret\nvalue")
        self.assertNotIn("secret", str(error.exception))
        self.assertNotEqual(
            ResolveRequest(authtoken="a").nonce, ResolveRequest(authtoken="a").nonce
        )

    def test_key_encoding_validity_and_small_order_points(self):
        raw = bytes(range(32))
        pub = base64.urlsafe_b64decode(self.signing.public_key_base64() + "=")
        pair = wire.SigningKey("test-key", base64.b64encode(raw + pub).decode())
        self.assertEqual(pair.public_key_base64(), self.signing.public_key_base64())
        for raw_key in [raw + bytes(32), raw[:16], b""]:
            with self.assertRaises(wire.WireError):
                wire.SigningKey("test", raw_key.hex())
        for key_id in ["bad key", "A" * 33, ""]:
            with self.assertRaises(wire.WireError):
                wire.PublicKey(key_id, pub.hex())
        for raw_key in [
            bytes(32),
            b"\1" + bytes(31),
            bytes.fromhex(
                "26e8958fc2b227b045c3f489f2ef98f0d5dfac05d3c63339b13802886d53fc05"
            ),
        ]:
            with self.assertRaises(wire.WireError):
                wire.PublicKey("weak", raw_key.hex())
        key = wire.PublicKey("test-key", pub.hex(), 100_000_123, 100_000_579)
        with patch.object(wire.time, "time_ns", return_value=100_000_000_000):
            body, headers = wire.sign_response(self.response, pair)
        headers[wire.KEY_ID_HEADER] = " TEST-KEY "
        for micros, ok in ((122, False), (123, True), (578, True), (579, False)):
            with patch.object(
                wire.time, "time_ns", return_value=(100_000_000 + micros) * 1000
            ):
                if ok:
                    self.assertEqual(
                        wire.verify_response(headers, body, [key], self.request),
                        self.response,
                    )
                else:
                    with self.assertRaises(wire.WireError):
                        wire.verify_response(headers, body, [key], self.request)

    def test_resolver_metadata_is_not_part_of_the_signed_reply(self):
        class LocalIdentity(ResolveResponse):
            issuer: str

        identity = LocalIdentity(issuer="nas", **self.response.model_dump())
        body, headers = wire.sign_response(identity, self.signing)
        self.assertNotIn(b'"issuer"', body)
        self.assertEqual(
            wire.verify_response(headers, body, [self.public], self.request),
            self.response,
        )
        with self.assertRaises(wire.WireError):
            wire.verify_response(
                headers, body, [self.public, self.public], self.request
            )

    def test_nonce_replay_is_reserved_only_after_signature_and_payload(self):
        body, headers = wire.sign_request(self.request, self.signing)
        reserve = Mock(side_effect=[True, False])
        for h, b, status in [
            ({}, body, 401),
            (headers, body + b" ", 401),
            (dict(headers, **{wire.SIGNATURE_HEADER: "bad!"}), body, 401),
            (dict(headers, **{wire.SIGNATURE_HEADER: "01" + "00" * 63}), body, 401),
            (dict(headers, **{wire.KEY_ID_HEADER.upper(): "test-key"}), body, 401),
            (headers, b"0" * (wire.MAX_RESOLVER_BODY_BYTES + 1), 413),
            (self.signing.sign(b"partner-auth.resolve.response.v1", body), body, 401),
        ]:
            with self.assertRaises(wire.WireError) as error:
                wire.verify_request(h, b, [self.public], reserve)
            self.assertEqual(error.exception.status_code, status)
        for bad in [
            b'{"authtoken":"' + b"x" * 256 + b'","nonce":"a"}',
            b"{",
            b'{"authtoken":"token"}',
            b'{"authtoken":"token","nonce":" "}',
            b'{"authtoken":"token","nonce":"a","nonce":"b"}',
            b'{"authtoken":"token","nonce":"a","partnerid":-1}',
        ]:
            bad = (
                b'{"info":{"server_id":"00000000-0000-4000-8000-000000000001","client_ip":"127.0.0.1","client_port":8080},"data":'
                + bad
                + b"}"
            )
            with self.assertRaises(wire.WireError) as error:
                wire.verify_request(
                    self.signing.sign(b"partner-auth.resolve.request.v1", bad),
                    bad,
                    [self.public],
                    reserve,
                )
            self.assertEqual(error.exception.status_code, 400)
        reserve.assert_not_called()
        self.assertEqual(
            wire.verify_request(headers, body, [self.public], reserve), self.request
        )
        with self.assertRaises(wire.WireError):
            wire.verify_request(headers, body, [self.public], reserve)
        self.assertEqual(reserve.call_args_list[0], reserve.call_args_list[1])
        self.assertNotIn(self.request.authtoken, reserve.call_args.args[0])
        self.assertEqual(reserve.call_args.args[1], 601)

    def test_response_binding_expiry_and_clock_skew(self):
        with patch.object(wire.time, "time_ns", return_value=1_000_000_000_000):
            for change in ({"nonce": "other"}, {"token_hash": "0" * 64}):
                body, headers = wire.sign_response(
                    self.response.model_copy(update=change), self.signing
                )
                with self.assertRaises(wire.WireError):
                    wire.verify_response(headers, body, [self.public], self.request)
            body, headers = wire.sign_response(
                self.response.model_copy(update={"expires_at": 1000}), self.signing
            )
            self.assertIsNone(
                wire.verify_response(headers, body, [self.public], self.request)
            )
            body, headers = wire.sign_response(self.response, self.signing)
        for seconds in (699, 1301):
            with (
                patch.object(
                    wire.time, "time_ns", return_value=seconds * 1_000_000_000
                ),
                self.assertRaises(wire.WireError),
            ):
                wire.verify_response(headers, body, [self.public], self.request)

    def test_http_client_only_uses_configured_target_and_bounded_replies(self):
        requests = []
        answer = self.response
        client = self.public
        server = wire.SigningKey("server", bytes(range(32, 64)).hex())
        keys = [wire.PublicKey("server", server.public_key_base64())]

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                data = self.rfile.read(int(self.headers["Content-Length"]))
                requests.append(
                    wire.verify_request(
                        dict(self.headers.items()), data, [client], lambda k, t: True
                    )
                )
                if self.path == "/missing":
                    self.send_error(404)
                    return
                if self.path == "/redirect":
                    self.send_response(307)
                    self.send_header("Location", "/other")
                    self.end_headers()
                    return
                body, headers = wire.sign_response(answer, server)
                self.send_response(200)
                for key, value in headers.items():
                    self.send_header(key, value)
                self.end_headers()
                self.wfile.write(
                    (b" " * 16385 if self.path == "/oversized" else b"") + body
                )

            def log_message(self, format: str, *args) -> None:
                pass

        http = self.enterContext(ThreadingHTTPServer(("127.0.0.1", 0), Handler))
        thread = threading.Thread(
            target=http.serve_forever, kwargs={"poll_interval": 0.01}
        )
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(http.shutdown)
        url = f"http://127.0.0.1:{http.server_port}"
        with patch.dict(
            runtime_options,
            {
                "UNISPY_PARTNER_AUTH_RESOLVER_REQUEST_KEY_ID": "test-key",
                "UNISPY_PARTNER_AUTH_RESOLVER_REQUEST_PRIVATE_KEY": bytes(
                    range(32)
                ).hex(),
                "HTTP_PROXY": "http://127.0.0.1:1",
                "NO_PROXY": "",
            },
        ):
            self.assertEqual(
                wire.resolve(
                    url + "/internal/partner-auth/resolve", self.request, keys
                ),
                self.response,
            )
            self.assertIsNone(wire.resolve(url + "/missing", self.request, keys))
            for target in [
                url + "/redirect",
                url + "/oversized",
                url + "?extra",
                "file:///tmp/invalid",
                "https://user:password@localhost/",
            ]:
                with self.assertRaises(wire.WireError):
                    wire.resolve(target, self.request, keys)
        self.assertEqual(requests, [self.request] * 4)
