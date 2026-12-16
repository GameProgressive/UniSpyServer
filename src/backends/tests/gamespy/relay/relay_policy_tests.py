from core.settings import runtime_options
from ipaddress import IPv4Address
from unittest import TestCase
from unittest.mock import patch

import core.contracts.gamespy.relay.requests as fnt
from backends.protocols.gamespy.relay.data import authorize


class PolicyTests(TestCase):
    def test_authorization(self):
        def peer(n):
            return fnt.Endpoint(
                ip=IPv4Address("127.0.0.1"),
                port=4000 + n,
                identity=str(n) * 64,
                generation=str(n) * 32,
                ready=True,
                consent=True,
            )

        a, b = peer(1), peer(2)
        req = fnt.PathRequest(session=17, peers=(a, b), certificate_hash="a" * 64)
        with patch.dict(
            runtime_options,
            UNISPY_GATEWAY_RPC_TOKEN="k" * 32,
            UNISPY_NATNEG_MODE="auto",
        ):
            grant = authorize(req)
            self.assertEqual(len(grant), 64)
            self.assertEqual(authorize(req), grant)
            self.assertNotEqual(
                authorize(req.model_copy(update={"session": 18})), grant
            )
            for change in (
                {"consent": False},
                {"ready": False},
                {"identity": a.identity},
                {"port": a.port},
            ):
                self.assertFalse(
                    authorize(
                        req.model_copy(
                            update={"peers": (a, b.model_copy(update=change))}
                        )
                    )
                )
            runtime_options["UNISPY_NATNEG_MODE"] = "relay"
            self.assertFalse(authorize(req))
