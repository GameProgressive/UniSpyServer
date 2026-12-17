import unittest
from unittest.mock import patch

from dnslib import DNSRecord

from frontends import desktop
from frontends.dns.aggregates import resolver
from frontends.dns.aggregates.resolver import exchange as resolver_exchange

from .service_tests import running, settings


class DesktopTests(unittest.TestCase):
    def test_ea_only(self):
        original = settings()
        self.assertEqual(set(original.domains), set(desktop.GROUPS))
        config = desktop.scoped_dns(original, ["electronic_arts"])
        self.assertIn("gamespy", original.domains)
        with (
            running(config) as services,
            patch.object(resolver, "exchange") as upstream,
        ):
            port = services[0].config.listening_port
            for tcp in (False, True):
                query = bytes(DNSRecord.question("pc.fesl.ea.com").pack())
                reply = DNSRecord.parse(
                    resolver_exchange(query, "127.0.0.1", tcp, port)
                )
                self.assertEqual(str(reply.rr[0].rdata), str(config.target_address))
                upstream.assert_not_called()
                request = DNSRecord.question("test.gamespy.com")
                upstream.return_value = bytes(request.reply().pack())
                packet = bytes(request.pack())
                self.assertEqual(
                    resolver_exchange(packet, "127.0.0.1", tcp, port),
                    upstream.return_value,
                )
                upstream.assert_called_once_with(packet, str(config.upstream[0]), tcp)
                upstream.reset_mock()

    def test_selection(self):
        with (
            patch.object(desktop, "gamespy_services") as gp,
            patch.object(desktop, "import_module") as module,
        ):
            module.return_value.services.return_value = []
            desktop.listeners(["electronic_arts", "electronic_arts"])
            gp.assert_not_called()
            self.assertEqual(module.call_count, len(desktop.GROUPS["electronic_arts"]))
            for call in module.call_args_list:
                self.assertTrue(call.args[0].startswith("frontends.electronic_arts."))
            for groups in ([], ["gamespy", "other"]):
                with self.assertRaises(ValueError):
                    desktop.listeners(groups)
                with self.assertRaises(ValueError):
                    desktop.scoped_dns(settings(), groups)
            gp.assert_not_called()
