import socket
import unittest
from contextlib import ExitStack, contextmanager
from pathlib import Path
from unittest.mock import patch

from dnslib import RCODE, RR, A, DNSRecord

from frontends.dns.aggregates import resolver
from frontends.dns.aggregates.resolver import exchange
from frontends.dns.applications.server_launcher import services
from frontends.library.network.backend_client import backend


@contextmanager
def running(settings: resolver.Settings):
    with ExitStack() as stack:
        listeners = services(settings)
        for listener in listeners:
            stack.callback(listener.stop)
        for listener in listeners:
            listener.start()
        yield listeners


def settings():
    config = resolver.load(Path(__file__).resolve().parents[4] / "common/dns/dns.json")
    assert config
    return config.model_copy(update={"listening_port": 0})


class DNSTests(unittest.TestCase):
    def test_network(self):
        config = settings()
        with (
            patch.object(backend, "post_json") as post,
            patch.object(backend, "post") as unregister,
            running(config) as listeners,
        ):
            udp, tcp = listeners
            port = udp.config.listening_port
            self.assertEqual(tcp.config.listening_port, port)
            for service in listeners:
                service.start_post_tasks()
                self.assertFalse(service._scheduler.jobs)
            with patch.object(resolver, "exchange") as upstream:
                for name in (
                    "gamespy.com.",
                    "TeSt.MS12.GAMESPY.com",
                    "bfbc2-pc.fesl.ea.com",
                    "gate1.jp.dnas.playstation.org",
                ):
                    for stream in (False, True):
                        query = DNSRecord.question(name)
                        reply = DNSRecord.parse(
                            exchange(bytes(query.pack()), "127.0.0.1", stream, port)
                        )
                        self.assertEqual(reply.header.id, query.header.id)
                        self.assertEqual(
                            str(reply.rr[0].rdata), str(config.target_address)
                        )
                        self.assertEqual(reply.rr[0].ttl, config.ttl)
                upstream.assert_not_called()
        post.assert_not_called()
        unregister.assert_not_called()
        with running(config.model_copy(update={"listening_port": port})):
            pass

    def test_logged_frames_match_socket_bytes(self):
        with running(settings()) as listeners:
            for stream, service in zip((False, True), listeners, strict=True):
                query = bytes(DNSRecord.question("gamespy.com.").pack())
                with self.assertLogs(service._logger.original_logger, "INFO") as logs:
                    answer = exchange(
                        query, "127.0.0.1", stream, service.config.listening_port
                    )
                for direction, packet in (("recv", query), ("send", answer)):
                    frame = (
                        len(packet).to_bytes(2, "big") + packet if stream else packet
                    )
                    self.assertTrue(
                        any(
                            entry.getMessage().endswith(
                                f"{f'[{direction}]':<12}: {frame!r}"
                            )
                            for entry in logs.records
                        )
                    )

    def test_frames(self):
        with running(settings()) as listeners:
            address = ("127.0.0.1", listeners[0].config.listening_port)
            with (
                socket.create_connection(address, timeout=2) as sock,
                sock.makefile("rb") as reader,
            ):
                frames = bytearray()
                for qtype in ["AAAA", "A"]:
                    packet = DNSRecord.question("nas.nintendowifi.net", qtype).pack()
                    frames.extend(len(packet).to_bytes(2, "big") + packet)
                sock.sendall(frames[:1])
                sock.sendall(frames[1:])
                for count in (0, 1):
                    size = int.from_bytes(reader.read(2), "big")
                    response = DNSRecord.parse(reader.read(size))
                    self.assertEqual(response.header.rcode, RCODE.NOERROR)
                    self.assertEqual(len(response.rr), count)

    def test_forward(self):
        stub = resolver.Resolver(settings())
        for domain in (
            "fakegamespy.com",
            "gamespy.com.example.org",
            "www.ea.com",
            "store.playstation.com",
        ):
            q = DNSRecord.question(domain)
            answer = q.reply()
            answer.add_answer(RR(q.q.qname, rdata=A("192.0.2.5")))
            wire = bytes(answer.pack())
            with patch.object(
                resolver, "exchange", side_effect=[TimeoutError(), wire]
            ) as send:
                self.assertEqual(stub.resolve(bytes(q.pack()), True), wire)
                self.assertEqual(send.call_count, 2)
        with patch.object(resolver, "exchange", side_effect=TimeoutError()):
            data = stub.resolve(bytes(DNSRecord.question("example.org").pack()), False)
            assert data
            self.assertEqual(DNSRecord.parse(data).header.rcode, RCODE.SERVFAIL)
        self.assertIsNone(stub.resolve(b"bad", False))

    def test_cleanup(self):
        config = settings()
        self.assertEqual(services(config.model_copy(update={"enabled": False})), [])
        with socket.socket() as tcp:
            tcp.bind(("127.0.0.1", 0))
            tcp.listen()
            address = tcp.getsockname()
            with self.assertRaises(OSError):
                services(config.model_copy(update={"listening_port": address[1]}))
            with socket.socket(type=socket.SOCK_DGRAM) as udp:
                udp.bind(address)
