"""SAKE packets through frontend dispatch, FastAPI validation and PostgreSQL."""

import os
import unittest
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler
from io import BytesIO
from threading import Barrier
from unittest.mock import Mock, patch
from urllib.parse import urlsplit
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.orm import Session

from backends.library.database.pg_orm import (
    Profiles,
    SakeStorage,
    Users,
    WebSession,
    get_engine,
)
from backends.library.database.sake import SakeRating, SakeTablePolicy
from backends.protocols.gamespy.presence_connection_manager import tickets
from backends.protocols.gamespy.web_services.data import issue_session
from core.configs import CONFIG
from core.contracts.http_data import HttpData
from core.log_manager import LogWriter
from frontends.gamespy.library.abstractions.connections import ServerParams
from frontends.gamespy.library.network.backend_client import backend
from frontends.gamespy.library.network.http_handler import HttpConnection
from frontends.gamespy.protocols.web_services.applications.client import Client
from frontends.gamespy.protocols.web_services.modules.sake.contracts.requests import (
    CreateRecordRequest,
    GetRecordLimitRequest,
    GetSpecificRecordsRequest,
    RateRecordRequest,
)

FIELDS = "<fields><string>score</string><string>recordid</string></fields>"


def soap(command, params="", table="players", credentials=""):
    return (
        '<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">'
        f'<soap:Body><{command} xmlns="http://gamespy.net/sake">'
        f"<gameid>1</gameid><tableid>{table}</tableid>{credentials}{params}"
        f"</{command}></soap:Body></soap:Envelope>"
    )


def score(value):
    return (
        "<values><RecordField><name>score</name><value><intValue>"
        f"<value>{value}</value></intValue></value></RecordField></values>"
    )


def specific(record_id):
    return f"<recordids><int>{record_id}</int></recordids>{FIELDS}"


def vote(record_id, rating):
    return f"<recordid>{record_id}</recordid><rating>{rating}</rating>"


class SakeContractTests(unittest.TestCase):
    def test_wire_value_types(self):
        def parse(kind, value):
            field = score(value).replace("intValue", kind)
            return CreateRecordRequest.gs_parse(
                HttpData(
                    path=None,
                    body=soap("CreateRecord", field),
                    headers={"SessionToken": "token"},
                )
            ).records["score"]["value"]

        self.assertIs(parse("booleanValue", "false"), False)
        self.assertIs(parse("booleanValue", "1"), True)
        self.assertEqual(parse("unicodeStringValue", ""), "")
        self.assertEqual(parse("shortValue", "-32768"), -32768)
        for kind, value in (
            ("byteValue", "256"),
            ("shortValue", "32768"),
            ("floatValue", "NaN"),
            ("binaryDataValue", "!"),
        ):
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                parse(kind, value)

    def test_single_element_arrays_and_limits(self):
        def request(cmd, payload=""):
            return HttpData(
                path=None, body=soap(cmd, payload), headers={"sessiontoken": "opaque"}
            )

        parsed = GetSpecificRecordsRequest.gs_parse(
            request("GetSpecificRecords", specific(9))
        )
        self.assertEqual(parsed.record_ids, {"int": ["9"]})
        self.assertEqual(parsed.fields, {"string": ["score", "recordid"]})
        self.assertIsInstance(
            GetRecordLimitRequest.gs_parse(request("GetRecordLimit")),
            GetRecordLimitRequest,
        )
        with self.assertRaises(ValueError):
            RateRecordRequest.gs_parse(request("RateRecord", vote(9, 256)))


@unittest.skipUnless(
    os.getenv("UNISPY_TEST_POSTGRES") == "1", "requires disposable PostgreSQL and Redis"
)
class SakeRecordsTests(unittest.TestCase):
    def setUp(self):
        from backends.routers.home import app

        self.api = TestClient(app)
        self.addCleanup(self.api.close)
        self.table = uuid4().hex
        self.users = []
        self.owners = []
        self.tokens = []
        self.addCleanup(self.cleanup_records)
        with Session(get_engine()) as db, db.begin():
            for _ in range(2):
                user = Users(email=f"{uuid4().hex}@example.test", password="unused")
                db.add(user)
                db.flush()
                profile = Profiles(user_id=user.id, nick=uuid4().hex)
                db.add(profile)
                db.flush()
                self.users.append(user.id)
                self.owners.append(profile.id)
                self.tokens.append(issue_session(db, 1, profile.id))
            db.add(SakeTablePolicy(game_id=1, table_id=self.table, limit_per_owner=2))
        self.enterContext(patch.object(backend, "post_json", side_effect=self.post))
        self.enterContext(patch.object(CONFIG.unittest, "is_raise_except", False))
        self.enterContext(patch.object(CONFIG.unittest, "is_collect_request", False))

    def cleanup_records(self):
        with Session(get_engine()) as db, db.begin():
            db.execute(delete(SakeStorage).where(SakeStorage.table_id == self.table))
            db.execute(
                delete(SakeTablePolicy).where(SakeTablePolicy.table_id == self.table)
            )
            db.execute(delete(WebSession).where(WebSession.profile_id.in_(self.owners)))
            db.execute(delete(Profiles).where(Profiles.id.in_(self.owners)))
            db.execute(delete(Users).where(Users.id.in_(self.users)))

    def post(self, url, *, json):
        response = self.api.post(urlsplit(url).path, json=json)
        return response.status_code, response.json()

    def request(
        self,
        cmd,
        payload="",
        player=0,
        expected: str | None = "Success",
        credentials="",
        headers=None,
    ):
        handler = Mock(
            spec=BaseHTTPRequestHandler,
            client_address=("127.0.0.1", 1234),
            wfile=BytesIO(),
        )
        handler.path = "/SakeStorageServer/StorageServer.asmx"
        handler.headers = (
            {"SessionToken": self.tokens[player]} if headers is None else headers
        )
        config = ServerParams(
            CONFIG.servers["WebServices"], Client, Mock(spec=LogWriter)
        )
        connection = HttpConnection(handler, config)
        connection.on_received(soap(cmd, payload, self.table, credentials).encode())
        handler.send_response.assert_called_once_with(200)
        response = ET.fromstring(handler.wfile.getvalue())
        if expected is not None:
            self.assertEqual(response.findtext(cmd + "Result"), expected)
        return response

    def test_quota_projection_and_record_isolation(self):
        first = self.request("CreateRecord", score(17)).findtext("recordid")
        second = self.request("CreateRecord", score(53)).findtext("recordid")
        limit = self.request("GetRecordLimit")
        self.assertEqual(
            (limit.findtext("limitPerOwner"), limit.findtext("numOwned")), ("2", "2")
        )
        self.request("CreateRecord", score(8), expected="RecordLimitReached")
        self.request("GetSpecificRecords", specific(first), 1, "RecordNotFound")
        self.request(
            "UpdateRecord", f"<recordid>{first}</recordid>" + score(3), 1, "NotOwned"
        )
        self.request("DeleteRecord", f"<recordid>{first}</recordid>", 1, "NotOwned")
        self.request("UpdateRecord", f"<recordid>{first}</recordid>" + score(23))
        response = self.request(
            "GetSpecificRecords",
            f"<recordids><int>{second}</int><int>{first}</int></recordids>{FIELDS}",
        )
        self.assertEqual(
            [v.text for v in response.findall(".//intValue/value")],
            ["23", first, "53", second],
        )
        response = self.request(
            "GetRandomRecords", FIELDS + "<filter>score &gt; 25</filter>"
        )
        self.assertEqual(response.findtext(".//intValue/value"), "53")
        self.request(
            "GetRandomRecords",
            FIELDS + "<filter>bad filter</filter>",
            expected="FilterInvalid",
        )
        self.assertEqual(
            self.request("GetRecordCount", "<filter>score &gt; 25</filter>").findtext(
                "count"
            ),
            "1",
        )
        self.assertEqual(
            self.request("GetRecordCount", player=1).findtext("count"), "0"
        )
        self.request("DeleteRecord", f"<recordid>{first}</recordid>")
        self.request("CreateRecord", score(8))

    def test_public_read_one_vote_per_profile_and_cascade(self):
        rid = self.request("CreateRecord", score(42)).findtext("recordid")
        self.request("RateRecord", vote(rid, 50), 1, "NoPermission")
        with Session(get_engine()) as db, db.begin():
            policy = db.get(SakeTablePolicy, (1, self.table))
            assert policy
            policy.public_read = True
        self.request("RateRecord", vote(rid, 100))
        self.request("RateRecord", vote(rid, 30), expected="AlreadyRated")
        self.request("RateRecord", vote(rid, 256), expected="FieldTypeInvalid")
        response = self.request("RateRecord", vote(rid, 200), 1)
        self.assertEqual(response.findtext("numRatings"), "2")
        self.assertEqual(response.findtext("averageRating"), "150.0")
        query = (
            "<fields><string>num_ratings</string><string>average_rating</string>"
            "<string>my_rating</string></fields><offset>0</offset><max>5</max>"
            f"<ownerids><int>{self.owners[0]}</int></ownerids>"
            "<sort>num_ratings desc</sort><filter>my_rating &gt; 120</filter>"
        )
        response = self.request("SearchForRecords", query, 1)
        self.assertEqual(
            [v.text for v in response.findall(".//value")], ["2", "150.0", "200"]
        )
        self.request("DeleteRecord", f"<recordid>{rid}</recordid>")
        with Session(get_engine()) as db:
            self.assertIsNone(db.get(SakeRating, (int(str(rid)), self.owners[1])))

    def test_concurrent_quota_and_rating(self):
        rid = self.request("CreateRecord", score(1)).findtext("recordid")
        gate = Barrier(2, timeout=10)

        def run(cmd, body):
            gate.wait()
            reply = self.request(cmd, body, expected=None)
            return reply.findtext(cmd + "Result")

        with ThreadPoolExecutor(max_workers=2) as pool:
            creates = [pool.submit(run, "CreateRecord", score(i)) for i in (2, 3)]
            self.assertCountEqual(
                [future.result() for future in creates],
                ["Success", "RecordLimitReached"],
            )
            votes = [pool.submit(run, "RateRecord", vote(rid, i)) for i in (20, 30)]
            self.assertCountEqual(
                [future.result() for future in votes], ["Success", "AlreadyRated"]
            )

    def test_banned_account_loses_web_session(self):
        with Session(get_engine()) as db, db.begin():
            user = db.get(Users, self.users[0])
            assert user
            user.banned = True
        self.request("GetRecordCount", expected="LoginTicketInvalid")

    def test_ticket_validation_and_write_policy(self):
        ticket = uuid4().hex[:22] + "__"
        credentials = (
            f"<loginTicket>{ticket}</loginTicket><secretKey>HA6zkS</secretKey>"
        )
        self.request(
            "GetMyRecords",
            FIELDS,
            credentials=credentials,
            headers={},
            expected="LoginTicketInvalid",
        )
        tickets.store.setex(tickets.key(ticket), 60, str(self.owners[0]))
        self.addCleanup(tickets.revoke, ticket)
        self.request("CreateRecord", score(5), credentials=credentials, headers={})
        self.assertEqual(
            self.request("GetMyRecords", FIELDS).findtext(".//intValue/value"), "5"
        )
        self.request(
            "GetMyRecords",
            FIELDS,
            credentials=credentials,
            expected="LoginTicketInvalid",
        )
        self.request(
            "GetMyRecords",
            FIELDS,
            credentials=credentials.replace("HA6zkS", "invalid"),
            headers={},
            expected="SecretKeyInvalid",
        )
        self.request(
            "GetMyRecords",
            FIELDS,
            headers={"sessiontoken": "expired"},
            expected="LoginTicketInvalid",
        )
        with Session(get_engine()) as db, db.begin():
            policy = db.get(SakeTablePolicy, (1, self.table))
            assert policy
            policy.allow_create = False
            policy.rateable = False
        self.request("CreateRecord", score(1), expected="NoPermission")
        self.request("RateRecord", vote(1, 20), expected="NotRateable")
