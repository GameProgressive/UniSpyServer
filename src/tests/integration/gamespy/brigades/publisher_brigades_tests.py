"""Brigades SOAP, login proofs, authorization and authenticated match ingestion."""

import hashlib
import json
import tempfile
import unittest
from uuid import uuid4
from importlib.resources import files
from unittest.mock import patch
from xml.etree import ElementTree as ET

import sqlalchemy as sa
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.library.database.gamespy import Profiles, Users
from backends.library.database.protocols.gamespy import GamespyBrigadesMessages
from backends.protocols.gamespy.brigades.handlers import BrigadesHandler
from backends.protocols.gamespy.brigades.requests import BrigadesRequest
from backends.protocols.gamespy.web_services.data import issue_session
from core.contracts.gateway import Request
from core.settings import runtime_options
from frontends.gamespy.protocols.web_services.modules.auth.contracts.responses import (
    LoginProfileResponse,
)
from frontends.gamespy.protocols.web_services.modules.auth.contracts.results import (
    LoginProfileResult,
)
from tests.integration.support.protocol_helpers import in_session

run_brigades = in_session(BrigadesHandler, BrigadesRequest)


PATH = "/BrigadesService.svc"


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "requires disposable PostgreSQL"
)
class BrigadesTests(unittest.TestCase):
    def setUp(self):
        self.db = Session(get_engine())
        self.addCleanup(self.db.close)
        self.profiles = []
        self.tokens = []
        for name in ("jg-ken", "jg-jane", "jg-max"):
            user = Users(email=f"{name}@example.invalid", password="synthetic")
            self.db.add(user)
            self.db.flush()
            profile = Profiles(user_id=user.id, nick=name)
            self.db.add(profile)
            self.db.flush()
            self.profiles.append(profile)
            self.tokens.append(issue_session(self.db, 1, profile.id, uuid4().hex))

    def post(
        self,
        action: str,
        fields: str = "",
        user: int = 0,
        *,
        status: int = 0,
        code: int = 0,
        cert: str = "",
    ) -> ET.Element:
        request = Request(
            method="POST",
            path=PATH,
            headers={
                "SOAPAction": f'"http://gamespy.net/brigades/2008/08/{action}"',
                **({"SessionToken": self.tokens[user]} if user >= 0 else {}),
            },
            body=f'<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"><s:Body><{action} xmlns="http://gamespy.net/brigades/2008/08"><Request><GameID>1</GameID>{cert}{fields}</Request></{action}></s:Body></s:Envelope>'.encode(),
        )
        response = run_brigades(self.db, request)
        self.assertEqual(response.status, 200)
        xml = ET.fromstring(response.body)
        for n in xml.iter():
            n.tag = n.tag.rsplit("}", 1)[-1]
        result = xml.find(".//" + action + "Result")
        assert result is not None
        self.assertEqual(result.findtext("StatusCode"), str(status), response.body)
        self.assertEqual(int(result.findtext("Status/Code", "0")), code, response.body)
        return result

    def create(self, recruiting=0):
        fields = f"<Brigade><GameID>1</GameID><Name>A &amp; B</Name><Tag>AB</Tag><CreatorProfileID>999</CreatorProfileID><LeaderProfileID>999</LeaderProfileID><RecruitingType>{recruiting}</RecruitingType></Brigade>"
        result = self.post("BrigadeUpdate", fields)
        self.bid = f"<BrigadeID>{result.findtext('BrigadeID')}</BrigadeID>"
        self.id_value = int(result.findtext("BrigadeID", "0"))
        self.assertGreater(self.id_value, 0)
        member = self.post("BrigadeByIDGet", self.bid)
        self.assertEqual(
            member.findtext("Brigade/LeaderProfileID"), str(self.profiles[0].id)
        )
        self.assertEqual(member.findtext("Brigade/Name"), "A & B")

    def perform(self, action: str, user: int, target: int = -1, code: int = 0):
        target_xml = (
            f"<TargetProfileID>{self.profiles[target].id}</TargetProfileID>"
            if target >= 0
            else ""
        )
        self.post(
            "BrigadeMemberPerformAction",
            self.bid + f"<Action>{action}</Action>" + target_xml,
            user,
            code=code,
        )

    def test_sdk_certificate_and_denials(self):
        fixture = json.loads(
            files("frontends.tests.gamespy.sdk")
            .joinpath("sdk_fix_packets.json")
            .read_text()
        )["Web"]["result"]
        profile = self.profiles[0]
        fixture.update(
            user_id=profile.user_id,
            profile_id=profile.id,
            profile_nick=profile.nick,
            unique_nick=profile.nick,
        )
        creds = LoginProfileResponse(
            LoginProfileResult(**fixture, session_token=self.tokens[0])
        )
        key = rsa.generate_private_key(public_exponent=65537, key_size=1024)
        with (
            tempfile.NamedTemporaryFile() as f,
            patch.dict(runtime_options, UNISPY_AUTH_KEY=f.name),
        ):
            runtime_options.pop("UNISPY_AUTH_PUBLIC_KEY", None)
            f.write(
                key.private_bytes(
                    serialization.Encoding.PEM,
                    serialization.PrivateFormat.PKCS8,
                    serialization.NoEncryption(),
                )
            )
            f.flush()
            creds.build()
            xml = ET.fromstring(creds.sending_buffer.body)
            cert = xml.find("certificate")
            assert cert is not None
            cert.tag = "LoginCertificate"
            proof = hashlib.md5(
                bytes.fromhex(xml.findtext("peerkeyprivate", "")).lstrip(b"\x00")
            ).hexdigest()
            payload = ET.tostring(cert, encoding="unicode") + f"<Proof>{proof}</Proof>"
            action = "EntitlementListByGameIDGet"
            result = self.post(action, user=-1, cert=payload)
            self.assertEqual(len(result.findall("EntitlementList/Entitlement")), 8)
            self.post(action, user=-1, cert=payload.replace(proof, 32 * "0"), status=3)
            self.post(
                action, user=-1, cert=payload.replace("jg-ken", "jg-jane"), status=3
            )
            self.post(action, user=1, cert=payload, status=3)
            self.post(action, user=-1, status=3)
        for body in [b"<!DOCTYPE root><root/>", b"<abc/>", b"<BrigadeSearch>"]:
            self.assertEqual(
                run_brigades(
                    self.db, Request(method="POST", path=PATH, body=body)
                ).status,
                400,
            )

    def test_membership_roles_messages_and_disband(self):
        self.create()
        self.perform("Invite", 1, 2, 16)
        self.perform("Invite", 0, 1)
        pending = self.post("BrigadeMemberBrigadeListByStatusGet", user=1)
        self.assertEqual(pending.findtext(".//BrigadeName"), "A & B")
        invited = self.post(
            "BrigadeMemberListByStatusGet", self.bid + "<Statuses>4</Statuses>"
        )
        self.assertEqual(invited.findtext(".//ProfileID"), str(self.profiles[1].id))
        self.perform("InviteAccept", 1)
        self.post("BrigadeMemberEmailAndNickUpdate", self.bid, 1)
        message = (
            f"<ToProfileID>{self.profiles[2].id}</ToProfileID><Message>Hi</Message>"
        )
        self.post("BrigadeMemberMessageSend", message, 1, code=14)
        self.perform("LeaveBrigade", 0, code=17)
        self.perform("BanMember", 1, 0, 22)
        rows = self.post("BrigadeMembersByBrigadeIDGet", self.bid).findall(
            ".//BrigadeMember"
        )
        self.assertEqual(len(rows), 2)
        target = (
            f"<BrigadeMemberID>{rows[1].findtext('BrigadeMemberID')}</BrigadeMemberID>"
        )
        role_data = f"<Role>{self.bid}<RoleName>Agent</RoleName></Role><EntitlementIDs>7</EntitlementIDs>"
        self.post("RoleUpdate", role_data, 1, code=22)
        role = self.post("RoleUpdate", role_data).findtext("RoleID")
        fields = self.bid + f"<RoleID>{role}</RoleID>"
        self.post("RoleEntitlementUpdate", fields + "<EntitlementID>1</EntitlementID>")
        rights = self.post("RoleEntitlementListByRoleIDGet", fields).findall(
            ".//EntitlementID"
        )
        self.assertEqual([r.text for r in rights], ["1", "7"])
        listed = self.post("RoleListByBrigadeIDGet", self.bid)
        self.assertEqual(
            [r.text for r in listed.findall(".//RoleName")],
            ["Leader", "Member", "Agent"],
        )
        assigned = self.post(
            "RoleEntitlementListByEntitlementIDGet",
            self.bid + "<EntitlementID>1</EntitlementID>",
        )
        self.assertEqual([r.text for r in assigned.findall(".//RoleID")], ["1", role])
        all_rights = self.post("RoleEntitlementListGet", self.bid)
        self.assertEqual(len(all_rights.findall(".//RoleEntitlement")), 11)
        self.post("BrigadeMemberUpdate", fields + target)
        self.perform("Invite", 1, 2)
        self.perform("InviteAccept", 2)
        self.post("BrigadeMessageSend", self.bid + "<Message>Hello</Message>", 1)
        self.assertEqual(
            self.db.scalar(
                sa.select(sa.func.count())
                .select_from(GamespyBrigadesMessages)
                .where(GamespyBrigadesMessages.brigade_id == sa.bindparam("id")),
                {"id": self.id_value},
            ),
            3,
        )
        self.post("BrigadeMemberMessageSend", message, 1)
        self.post("RoleEntitlementRemove", fields + "<EntitlementID>1</EntitlementID>")
        self.post("RoleRemove", self.bid + "<RoleID>2</RoleID>", code=21)
        self.post("RoleRemove", fields)
        self.post("BrigadeMemberPromoteLeader", self.bid + target)
        self.post("BrigadeDisband", self.bid, code=20)
        self.post("BrigadeDisband", self.bid, 1)
        self.post("BrigadeByIDGet", self.bid, code=6)

    def test_moderated_search_and_history(self):
        self.create(1)
        self.perform("RequestJoin", 1)
        self.perform("RequestAccept", 0, 1)
        self.post("BrigadeSearch", code=31)
        self.post("BrigadeSearch", "<SearchPattern>A &amp; B</SearchPattern>")
        self.post("PlayerSearch", "<SearchPattern>jane</SearchPattern>")
        self.post(
            "BrigadesByProfileIDGet",
            f"<TargetProfileID>{self.profiles[1].id}</TargetProfileID>",
        )
        self.post("BrigadeHistoryGet", self.bid, 1)

        def record(token):
            return run_brigades(
                self.db,
                Request(
                    method="POST",
                    path="/internal/brigades/matches",
                    headers={"Authorization": f"Bearer {token}"},
                    body=json.dumps(
                        {
                            "brigade_id": self.id_value,
                            "match_id": 81,
                            "instigating_profile_id": self.profiles[0].id,
                            "access_level": 4,
                            "action": "Win",
                            "notes": "4:1",
                        }
                    ).encode(),
                ),
            ).status

        with patch.dict(runtime_options, UNISPY_BRIGADES_INTERNAL_TOKEN="temporary"):
            self.assertEqual(record("wrong"), 401)
            self.assertEqual(record("temporary"), 204)
        match = self.post("BrigadeMatchHistoryGet", "<MatchID>81</MatchID>", 1)
        self.assertEqual(match.findtext(".//Notes"), "4:1")
        self.post("BrigadeMatchHistoryGet", "<MatchID>81</MatchID>", 2, code=30)
        self.post("BrigadeLogoUpdate", self.bid + "<FileID>2</FileID>", status=1)
