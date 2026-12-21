from frontends.nintendo_wifi_connection.protocols.nintendo_authentication_server.contracts.wire import (
    dwc_user_name,
)
import unittest
from unittest.mock import patch
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.library.database.partner_auth import Partner, PartnerRule, PartnerToken
from backends.library.database.protocols.nintendo_wifi_connection import (
    DwcNasAccounts,
    DwcNasLogins,
    DwcNasProfiles,
)
from backends.protocols.nintendo_wifi_connection import (
    nintendo_authentication_server as nas,
)
from backends.protocols.nintendo_wifi_connection.nintendo_authentication_server.handlers import (
    NASHandler,
)
from backends.protocols.nintendo_wifi_connection.nintendo_authentication_server.requests import (
    NASRequest,
)
from backends.protocols.gamespy.partner import with_grant
from frontends.verification.login import partner_binding
from backends.services.partner_auth import service
from backends.services.partner_auth.wire import opaque_token_hash
from frontends.nintendo_wifi_connection.library.form import (
    decode_dwc_form,
    encode_dwc_form,
)
from core.contracts.nintendo_wifi_connection.http import Request
from core.settings import runtime_options
from tests.integration.support.protocol_helpers import in_session

run_nas = in_session(NASHandler, NASRequest)


class NasWireTests(unittest.TestCase):
    def test_console_forms(self):
        fields = decode_dwc_form(
            b"action=bG9naW4%2A&gsbrcd=Uk1DSjFyb2p0MGU%2A&userid=MDAwMDAwMDEwMg%2A%2A"
            b"&ingamesn=AG4AbwAgAG4AYQBtAGU%2A&sdkver=MDAxMDAw&gamecd=Uk1DUA%2A%2A"
            b"&makercd=MDE%2A&unitcd=MQ%2A%2A"
        )
        self.assertEqual(fields["action"], "login")
        self.assertEqual(fields["userid"], "0000000102")
        self.assertEqual(fields["gamecd"], "RMCP")
        self.assertEqual(fields["ingamesn"], "no name")
        self.assertEqual(dwc_user_name(12345, fields["gsbrcd"]), "000000c1pRMCJ1rojt0e")
        for body, name in (
            (b"ingamesn=bgBvACAAbgBhAG0AZQA*", "no name"),
            (b"unitcd=MQ**&ingamesn=QjA*&unitcd=MA**", "あ"),
            (b"unitcd=MQ**&ingamesn=2D3eAA**", "😀"),
        ):
            self.assertEqual(decode_dwc_form(body)["ingamesn"], name)
        self.assertEqual(
            decode_dwc_form(b"unitcd=MA**&devname=5WUsZw**")["devname"], "日本"
        )

    def test_strict_rejection_and_bounds(self):
        for invalid in (
            b"action=login",
            b"action=AB**",
            b"action=\xff",
            b"unitcd=MA**&devname=QQ**",
            b"unitcd=MQ**&ingamesn=2AA*",
            b"&".join([b"x=MA**"] * 129),
            b"a" * 65 + b"=MA**",
            ("é" * 33 + "=MA**").encode(),
            b"x=" + b"A" * 16388,
        ):
            with self.subTest(prefix=invalid[:30]), self.assertRaises(ValueError):
                decode_dwc_form(invalid)
        self.assertEqual(decode_dwc_form(b"&".join([b"x=MA**"] * 128)), {"x": "0"})
        with self.assertRaises(ValueError):
            dwc_user_name(2**43, "RMCJ1rojt0e")

    def test_probe_and_errors(self):
        with (
            Session() as db,
            patch.dict(runtime_options, UNISPY_NAS_NODE_HEADER="test-node"),
        ):
            probe = run_nas(db, Request(method="GET", path="/"))
            self.assertEqual(probe.body, b"ok")
            self.assertEqual(probe.headers["node"], "test-node")
            self.assertEqual(probe.headers["server"], "BigIP")
            self.assertEqual(probe.headers["x-organization"], "Nintendo")
            for request, status in (
                (Request(method="GET", path="/ac"), 405),
                (Request(method="GET", path="/internal/partner-auth/resolve"), 404),
                (Request(method="POST", path="/ac", body=b"action=login"), 400),
                (Request(method="POST", path="/pr", body=b"x" * 16385), 413),
            ):
                self.assertEqual(run_nas(db, request).status, status)

    def test_profanity_words_and_regions(self):
        env = {
            "UNISPY_NAS_PROFANITY_FILE": "",
            "UNISPY_NAS_PROFANITY_TERMS": "blocked,JP:regionalword, E:local",
        }
        with Session() as db, patch.dict(runtime_options, env):
            body = encode_dwc_form(
                {"words": "clean\tB-l-o-c-k-e-d\tregional word\tLOCAL\t"}
            )
            reply = decode_dwc_form(
                run_nas(db, Request(method="POST", path="/pr", body=body)).body
            )
            self.assertEqual(reply["prwords"], "01110")
            self.assertEqual(reply["returncd"], "000")
            self.assertEqual(reply["prwordsA"], "01000")
            self.assertEqual(reply["prwordsE"], "01010")
            self.assertEqual(reply["prwordsJ"], "01100")
            self.assertEqual(reply["prwordsJ"], reply["prwordsP"])
            empty = decode_dwc_form(
                run_nas(db, Request(method="POST", path="/pr")).body
            )
            self.assertEqual(empty["prwords"], "")


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "requires disposable PostgreSQL"
)
class NasAccountTests(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(Session(get_engine()))
        self.issuer = "nas-" + uuid4().hex
        self.enterContext(
            patch.dict(
                runtime_options,
                {
                    "UNISPY_NAS_REMOTE_AUTH_ISSUER": self.issuer,
                    "UNISPY_NAS_REMOTE_AUTH_TOKEN_TTL_SECS": "900",
                    "UNISPY_NAS_LOGIN_RETENTION_SECS": "3600",
                    "UNISPY_NAS_DLS1_HOST": "",
                    "UNISPY_NAS_REQUIRE_PASSWORD": "0",
                },
            )
        )
        self.db.add(Partner(issuer=self.issuer))
        self.db.flush()
        self.rule = PartnerRule(
            issuer=self.issuer, partner_id=11, namespace_id=16, game_names=["gmtest"]
        )
        self.db.add(self.rule)
        self.db.flush()
        created = self.call("acctcreate")
        self.assertEqual(created["returncd"], "002")
        self.userid = created["userid"]
        self.assertTrue(0 < int(self.userid) < 2**43)

    def call(self, action: str, **data: str | bytes) -> dict[str, str]:
        body = encode_dwc_form({"action": action, **data})
        reply = run_nas(
            self.db,
            Request(
                method="POST",
                path="/ac",
                body=body,
                client_ip="::1",
                headers={"host": "nas.example.test,second.example.test"},
            ),
        )
        self.assertEqual(reply.status, 200)
        fields = decode_dwc_form(reply.body)
        self.assertRegex(fields["datetime"], r"^[0-9]{14}$")
        return fields

    def login(self, branch: str = "RMCJ1rojt0e", **data: str | bytes) -> dict[str, str]:
        return self.call("login", userid=self.userid, gsbrcd=branch, **data)

    def test_grant_and_cross_protocol_identity(self):
        result = self.login(gamecd="RMCP", devtime="260512202643")
        self.assertEqual(result["returncd"], "001")
        token, challenge = result["token"], result["challenge"]
        self.assertRegex(token, r"^[a-f0-9]{32}$")
        self.assertRegex(challenge, r"^[a-f0-9]{8}$")
        resolved = service.resolve(self.db, token, 0, 0)
        assert resolved
        name = dwc_user_name(int(self.userid), "RMCJ1rojt0e")
        self.assertEqual(resolved.partner_account_key, self.userid)
        self.assertEqual(resolved.partner_profile_key, name)
        self.assertEqual(resolved.email, f"{name}@nds")
        binding = partner_binding(token, challenge)
        self.assertNotEqual(binding, challenge)
        self.assertEqual(resolved.partner_challenge, binding)
        self.assertEqual((resolved.partnerid, resolved.namespaceid), (11, 16))
        self.assertIsNone(with_grant(self.db, token, "wrong", "gmtest"))
        self.assertIsNone(with_grant(self.db, token, binding, "other"))
        first = with_grant(self.db, token, binding, "gmtest")
        assert first
        self.assertEqual(first[2].unique_nick, name)
        second = self.login()
        again = with_grant(
            self.db,
            second["token"],
            partner_binding(second["token"], second["challenge"]),
            "gmtest",
        )
        assert again
        self.assertEqual(first[1].id, again[1].id)
        other = self.login(branch="ADAE1rojt0e")
        third = with_grant(
            self.db,
            other["token"],
            partner_binding(other["token"], other["challenge"]),
            "gmtest",
        )
        assert third
        self.assertEqual(first[0].id, third[0].id)
        self.assertNotEqual(first[1].id, third[1].id)
        self.assertTrue(service.revoke(self.db, token))
        self.assertIsNone(with_grant(self.db, token, binding, "gmtest"))

    def test_profile_updates_and_rejected_login_preserves_previous_values(self):
        self.login(unitcd="0", devname="日本".encode("utf-16-le"), lang="00")
        self.login(lang="01")
        self.rule.enabled = False
        self.assertEqual(self.login(lang="02")["returncd"], "3915")
        row = self.db.execute(
            sa.select(
                DwcNasProfiles.devname, DwcNasProfiles.ingamesn, DwcNasProfiles.lang
            )
            .select_from(DwcNasProfiles)
            .where(DwcNasProfiles.userid == sa.bindparam("userid")),
            {"userid": int(self.userid)},
        ).one()
        self.assertEqual(tuple(row), ("日本", "日本", "01"))

    def test_rejects_bad_actions_unknown_accounts_and_malformed_fields(self):
        removed = self.call("acctcreate")["userid"]
        self.db.execute(
            sa.delete(DwcNasAccounts)
            .where(DwcNasAccounts.userid == sa.bindparam("userid"))
            .execution_options(synchronize_session=False),
            {"userid": int(removed)},
        )
        for result in (
            self.call("unknown"),
            self.call("login", userid=self.userid, gamecd="RMCP"),
            self.login(branch="RMCJ1rojt0-"),
            self.login(gamecd="invalid"),
            self.call(
                "svcloc", userid=self.userid, gamecd="invalid", gsbrcd="RMCJ1rojt0e"
            ),
            self.call("svcloc", userid="1" * 8000, gamecd="RMCP"),
            self.call("login", userid="0", gsbrcd="RMCJ1rojt0e"),
            self.call("svcloc", userid=str(2**43), gamecd="RMCP"),
            self.call("svcloc", userid=removed, gamecd="RMCP"),
            self.call("login", userid=removed, gsbrcd="RMCJ1rojt0e"),
        ):
            self.assertEqual(result["returncd"], "3915")
            self.assertNotIn("token", result)
            self.assertNotIn("servicetoken", result)
        with patch.dict(
            runtime_options, UNISPY_NAS_REMOTE_AUTH_ISSUER="untrusted-" + uuid4().hex
        ):
            self.assertEqual(self.login()["returncd"], "3915")

    def test_password_policy_defaults_to_required(self):
        with patch.dict(runtime_options):
            runtime_options.pop("UNISPY_NAS_REQUIRE_PASSWORD", None)
            self.assertEqual(self.call("acctcreate")["returncd"], "3915")
            self.assertEqual(self.login()["returncd"], "3915")

    def test_required_password_cannot_be_bypassed_by_service_location_or_legacy_account(
        self,
    ):
        def locate(password: str):
            return self.call(
                "svcloc", userid=self.userid, gamecd="RMCP", svc="9000", passwd=password
            )

        passwd = uuid4().hex
        with patch.dict(runtime_options, UNISPY_NAS_REQUIRE_PASSWORD="1"):
            self.assertEqual(self.call("acctcreate")["returncd"], "3915")
            self.assertEqual(self.login(passwd=passwd)["returncd"], "3915")
            self.assertEqual(locate(passwd)["returncd"], "3915")
            self.userid = self.call("acctcreate", passwd=passwd)["userid"]
            self.assertEqual(self.login()["returncd"], "3915")
            self.assertEqual(self.login(passwd="wrong")["returncd"], "3915")
            self.assertEqual(self.login(passwd=passwd + "\x00")["returncd"], "3915")
            self.assertEqual(locate("wrong")["returncd"], "3915")
            self.assertEqual(self.login(passwd=passwd)["returncd"], "001")
            self.assertEqual(locate(passwd)["returncd"], "007")
            row = self.db.execute(
                sa.select(DwcNasAccounts.grant_envelope, DwcNasAccounts.account_grant)
                .select_from(DwcNasAccounts)
                .where(DwcNasAccounts.userid == sa.bindparam("userid")),
                {"userid": int(self.userid)},
            ).one()
            from frontends.library.passwords import unlock

            self.assertEqual(
                unlock("nas", passwd.encode(), row.grant_envelope), row.account_grant
            )
            self.assertNotEqual(row.account_grant, passwd)
        self.assertEqual(self.login()["returncd"], "3915")
        self.assertEqual(locate("")["returncd"], "3915")

    def test_service_location_tokens_and_devtime(self):
        loc = self.call(
            "svcloc",
            userid=self.userid,
            gsbrcd="RMCJ1rojt0e",
            svc="9000",
            devtime="260512202643",
        )
        self.assertEqual(loc["returncd"], "007")
        self.assertEqual(loc["svchost"], "nas.example.test")
        self.assertEqual(nas.login_devtime(self.db, loc["token"]), "260512202643")
        self.assertIsNone(nas.login_devtime(self.db, "absent"))
        self.assertIsNone(service.resolve(self.db, loc["token"], 11, 16))
        with patch.dict(runtime_options, UNISPY_NAS_DLS1_HOST="dls.example.test/"):
            loc = self.call("svcloc", userid=self.userid, gamecd="RMCP", svc="9001")
            self.assertEqual(loc["svchost"], "dls.example.test")
            self.assertIn("servicetoken", loc)
            self.assertNotIn("token", loc)
            loc = self.call("svcloc", userid=self.userid, gamecd="RMCP", svc="0000")
            self.assertEqual(loc["svchost"], "n/a")
            self.assertIn("servicetoken", loc)

    def test_login_retention_never_purges_unexpired_grants(self):
        token = self.login(devtime="260512202643")["token"]
        params = {"hash": opaque_token_hash(token)}
        self.db.execute(
            sa.update(DwcNasLogins)
            .values(
                {
                    "issued_at": (
                        sa.func.current_timestamp()
                        - sa.cast(sa.literal("2 hours"), pg.INTERVAL)
                    )
                }
            )
            .where(DwcNasLogins.token_hash == sa.bindparam("hash"))
            .execution_options(synchronize_session=False),
            params,
        )
        self.assertIsNone(nas.login_devtime(self.db, token))
        self.login()
        self.assertIsNotNone(service.resolve(self.db, token, 11, 16))
        self.db.execute(
            sa.update(PartnerToken)
            .values({"expires_at": 0})
            .where(PartnerToken.token_hash == sa.bindparam("hash"))
            .execution_options(synchronize_session=False),
            params,
        )
        with patch.dict(runtime_options, UNISPY_NAS_LOGIN_RETENTION_SECS="0"):
            self.login()
            self.assertEqual(nas.login_devtime(self.db, token), "260512202643")
        self.login()
        for model in (DwcNasLogins, PartnerToken):
            self.assertIsNone(
                self.db.scalar(
                    sa.select(model.token_hash).where(
                        model.token_hash == params["hash"]
                    )
                )
            )
