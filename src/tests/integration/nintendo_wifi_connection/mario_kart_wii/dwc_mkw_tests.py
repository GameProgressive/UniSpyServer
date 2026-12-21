"""RaceService SOAP and operator integration using synthetic Wii binary fixtures."""

import base64
import binascii
import json
import struct
import time
import unittest
from unittest.mock import patch

import sqlalchemy as sa
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.library.database.protocols.nintendo_wifi_connection import DwcMkwRankings
from backends.protocols.nintendo_wifi_connection import mario_kart_wii as mkw
from backends.protocols.nintendo_wifi_connection.mario_kart_wii.handlers import (
    MKWRaceHandler,
)
from backends.protocols.nintendo_wifi_connection.mario_kart_wii.requests import (
    MKWRaceRequest,
)
from core.contracts.nintendo_wifi_connection.http import Request
from core.settings import runtime_options
from frontends.nintendo_wifi_connection.protocols.mario_kart_wii.contracts.wire import (
    SOAP_PATH,
)
from tests.integration.support.protocol_helpers import in_session

run_mkw = in_session(MKWRaceHandler, MKWRaceRequest)


def _b64(body: bytes) -> str:
    return base64.b64encode(body).decode()


def _user() -> bytes:
    mii = bytearray(74)
    mii[3] = ord("A")
    mii[39] = 0x30
    return bytes(mii) + struct.pack(">H4B", binascii.crc_hqx(mii, 0), 3, 10, 20, 30)


def _course() -> bytes:
    # A minimal RKCT competition with a Yaz0 literal stream, U8 directory
    # structure and fifteen empty KMP sections. No title assets are needed.
    sections = b"KTPT ENPT ENPH ITPT ITPH CKPT CKPH GOBJ POTI AREA CAME JGPT CNPT MSPT STGI".split()
    kmp = struct.pack(">4sIHHI15I", b"RKMD", 196, 15, 76, 0x9D8, *range(0, 120, 8))
    kmp += b"".join(tag + bytes(4) for tag in sections)
    names = b"\0course.kmp\0AIParam\0ItemSlotTable\0"
    u8 = struct.pack(">4I16x", 0x55AA382D, 32, 48 + len(names), 128)
    u8 += struct.pack(
        ">12I",
        1 << 24,
        0,
        4,
        1,
        128,
        len(kmp),
        (1 << 24) | 12,
        0,
        3,
        (1 << 24) | 20,
        0,
        4,
    )
    u8 = (u8 + names).ljust(128, b"\0") + kmp
    yaz = struct.pack(">4sI8x", b"Yaz0", len(u8)) + b"".join(
        b"\xff" + u8[n : n + 8] for n in range(0, len(u8), 8)
    )
    return (
        struct.pack(
            ">4sII4x4s50xH4x4s", b"RKCT", 80 + len(yaz), 80, b"RKCO", 600, b"RKCS"
        )
        + yaz
    )


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "requires disposable PostgreSQL"
)
class RaceTests(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(Session(get_engine()))
        self.enterContext(
            patch.dict(
                runtime_options,
                UNISPY_MKW_RACE_INTERNAL_TOKEN="race",
                UNISPY_MKW_RACE_DOWNLOAD_GAME_ID="1687",
            )
        )

    def admin(self, resource, **data):
        return run_mkw(
            self.db,
            Request(
                method="POST",
                path=mkw.ADMIN + resource,
                headers={"authorization": "Bearer race"},
                body=json.dumps({"game_id": 1687, **data}).encode(),
            ),
        )

    def soap(self, action, extra="", course=7):
        common = (
            f"<gameid>1687</gameid><regionid>0</regionid><courseid>{course}</courseid>"
        )
        content = common + extra
        if action == "SubmitScores":
            content = f"<gameData>{content}</gameData>"
        xml = f'<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"><s:Body><{action} xmlns="http://gamespy.net/RaceService/">{content}</{action}></s:Body></s:Envelope>'
        result = run_mkw(
            self.db,
            Request(
                method="POST",
                path=SOAP_PATH,
                headers={"soapaction": f'"http://gamespy.net/RaceService/{action}"'},
                body=xml.encode(),
            ),
        )
        self.assertEqual(result.status, 200)
        return result.body.decode()

    def submit(self, profile=1, score=1400, course=7, mode=0, user=None):
        if user is None:
            user = _user()
        return self.soap(
            "SubmitScores",
            f"<profileid>{profile}</profileid><scoremode>{mode}</scoremode><ScoreDatas><ScoreData><courseid>{course}</courseid><time>{score}</time><playerinfobase64>{_b64(user)}</playerinfobase64></ScoreData></ScoreDatas>",
        )

    def test_submit_rank_and_ghost_lifetime(self):
        for i in range(1, 13):
            self.assertIn("<responseCode>0", self.submit(i, 1000 + i))
        self.assertIn("<responseCode>0", self.submit(1, 3000))
        top = self.soap("GetTopTenRankings")
        self.assertIn("<RankingDataResponse ", top)
        self.assertIn("<numrecords>10</numrecords>", top)
        self.assertIn("<ownerid>1</ownerid><rank>1</rank><time>1001</time>", top)
        self.assertIn(
            "<numrecords>11",
            self.soap("GetTenAboveRankings", "<profileid>12</profileid>"),
        )
        self.assertIn(
            "<numrecords>0",
            self.soap("GetTenAboveRankings", "<profileid>13</profileid>"),
        )
        self.assertIn(
            "<ownerid>12</ownerid><rank>12",
            self.soap("GetFriendRankings", "<profileid>12</profileid>"),
        )

        def ghost(score):
            return self.soap(
                "SubmitGhost",
                f"<profileid>1</profileid><score>{score}</score><fileid>42</fileid>",
            )

        self.assertIn("<SubmitGhostResult>7", ghost(999))
        self.assertIn("<SubmitGhostResult>0", ghost(1001))
        query = (
            sa.select(DwcMkwRankings.ghost_file)
            .select_from(DwcMkwRankings)
            .where(DwcMkwRankings.profile_id == sa.literal(1))
        )
        self.assertEqual(self.db.scalar(query), 42)
        self.assertIn("<responseCode>0", self.submit(score=999))
        self.assertIsNone(self.db.scalar(query))

    def test_parser_and_admission(self):
        for user in (
            _user()[:76],
            bytes(80),
            _user()[:76] + b"\x04\0\0\0",
            b"\x01" + _user()[1:],
        ):
            self.assertIn("<responseCode>7", self.submit(user=user))
        for bad in (b"<!DOCTYPE a><SubmitScores/>", b"<abc/>", b"\xff"):
            self.assertEqual(
                run_mkw(
                    self.db, Request(method="POST", path=SOAP_PATH, body=bad)
                ).status,
                400,
            )
        self.assertIn("<numrecords>0", self.soap("GetTopTenRankings"))
        self.assertEqual(
            run_mkw(self.db, Request(method="POST", path=mkw.ADMIN + "regions")).status,
            401,
        )

    def test_region_and_contest(self):
        self.assertIn("<regionname>Worldwide", self.soap("GetRegionalData"))
        self.assertEqual(
            self.admin("regions", region_id=1, region_name="A & B").status, 204
        )
        self.assertIn("<regionname>A &amp; B", self.soap("GetRegionalData"))
        self.assertIn("<responseCode>7", self.soap("GetContestData"))
        self.assertEqual(
            self.admin(
                "contests",
                region_id=0,
                course_id=7,
                contest_message="Test",
                special_message="",
                ghosts=[
                    {
                        "profile_id": 22,
                        "course_id": 7,
                        "level": 2,
                        "raw_data_hex": "AB09",
                    }
                ],
            ).status,
            204,
        )
        self.assertIn("<rawdata>ab09", self.soap("GetContestData"))

    def test_competition_distmap_scope_and_rotation(self):
        key = {"competition_id": 1, "rkc_source": "test"}
        track = _course()
        self.assertEqual(
            self.admin("competitions", **key, rkc_payload_base64=_b64(track)).status,
            204,
        )
        self.assertEqual(
            self.admin(
                "competitions", **key, rkc_payload_base64=_b64(track[:-4])
            ).status,
            400,
        )
        locale = {"region": "eu", "language": "en"}
        self.assertEqual(
            self.admin(
                "competition-localizations",
                **locale,
                competition_id=1,
                title="Cup",
                wii_description="Fast",
                text_source="test",
            ).status,
            204,
        )
        event = {
            **locale,
            "race_service_course_id": 40,
            "event_id": 98,
            "active_until": int(time.time()) + 3600,
        }
        self.assertEqual(
            self.admin("active-competition", **event, competition_id=1).status, 204
        )
        entry = struct.pack(">III", 9, 1200, 1000) + _user()[:76] + bytes(136)
        self.assertEqual(
            self.admin(
                "track-rankings", **locale, payload_base64=_b64(entry * 66)
            ).status,
            204,
        )
        self.assertEqual(
            self.admin(
                "special-ghosts", **locale, entries_base64=[_b64(bytes(132))]
            ).status,
            204,
        )
        payload = run_mkw(
            self.db, Request(method="GET", path="/raceservice/maindl_eu_en.ashx")
        ).body
        self.assertEqual(len(payload), 0xBC00)
        self.assertEqual(struct.unpack_from(">BHI", payload, 0x25), (1, 40, 98))
        self.assertEqual(payload[0x800:0x41C0], entry * 66)
        self.assertEqual(payload[0x41C0 : 0x41C0 + len(track)], track)
        self.assertEqual(struct.unpack_from(">I", payload, 0x7F4)[0], 136)
        self.assertIn("<responseCode>7", self.submit(2, 10000, 40, 1))
        self.assertIn("<responseCode>0", self.submit(2, 9999, 40, 1))
        self.assertIn("<time>9999", self.soap("GetTopTenRankings", course=161))
        self.assertIn("<time>9999", self.soap("GetTopTenRankings", course=40))
        event["event_id"] = 99
        self.assertEqual(self.admin("active-competition/rotate", **event).status, 200)
        self.assertIn("<numrecords>0", self.soap("GetTopTenRankings", course=40))

    def test_mail_and_message_download(self):
        args = {
            "from_mlid": "w1234567890123456",
            "to_mlid": "w0000000000000002",
            "date": "01 Jan 2000 00:00:00 -0000",
            "message_id": "mail",
        }
        for mail in (
            {"kind": "challenge_script", "sender_dwc_id": 5},
            {
                "kind": "challenge",
                "sender_dwc_id": 3,
                "friend_player_id": 9,
                "ghost_base64": "AA==",
            },
            {
                "kind": "records",
                "sender_dwc_id": 7,
                "slot": 2,
                "body_base64": _b64(bytes(0x430)),
            },
            {"kind": "inv_reply", "payload_base64": _b64(bytes(36))},
            {"kind": "visible_invite", "tag": 5, "text": "Hello"},
        ):
            reply = json.loads(self.admin("wc24-mail", **args, mail=mail).body)
            self.assertIn(b"MIME-Version: 1.0", base64.b64decode(reply["body_base64"]))
        name = "messagedl_eu_en.ashx"
        self.assertEqual(
            self.admin(
                "download-artifacts", file_name=name, payload_base64=_b64(bytes(320))
            ).status,
            400,
        )
        payload = (
            b"--BoundaryForDL200712201633/8128669\r\nContent-Type: message/rfc822\r\n\r\n"
            b"X-Wii-MB-NoReply: -\r\nX-Wii-AppId: 3-524D4350-3031\r\nX-Wii-Cmd: 00042019\r\nX-Wii-Tag: 00001000\r\nX-Wii-IconNew: 524D4350\r\n"
            b'Content-Type: multipart/mixed; boundary="test"\r\n\r\n--test\r\nContent-Type: text/plain; charset=utf-16BE\r\n'
            b"Content-Transfer-Encoding: base64\r\n\r\nAEE=\r\n--test\r\nContent-Type: application/octet-stream\r\n"
            b"Content-Transfer-Encoding: base64\r\n\r\nAAAABQ==\r\n--test--\r\n--BoundaryForDL200712201633/8128669--\r\n"
        )
        self.assertEqual(
            self.admin(
                "download-artifacts", file_name=name, payload_base64=_b64(payload)
            ).status,
            204,
        )
        path = "/raceservice/" + name
        result = run_mkw(self.db, Request(method="GET", path=path))
        self.assertEqual(result.body, payload)
        self.assertEqual(
            run_mkw(
                self.db,
                Request(
                    method="GET",
                    path=path,
                    headers={"if-modified-since": result.headers["last-modified"]},
                ),
            ).status,
            304,
        )
