"""Synthetic Arcade publications, membership, uploads and Arena snapshots."""

import hashlib
import io
import json
import secrets
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

import sqlalchemy as sa
from cryptography.fernet import Fernet
from PIL import Image
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.atlas import AtlasStatistic
from backends.library.database.engine import get_engine
from backends.library.database.gamespy import Games, GameServerCaches, Profiles, Users
from backends.library.database.protocols.common import (
    CommonArcadeChatclubs,
    CommonChatChannels,
)
from backends.library.database.protocols.gamespy import (
    GamespyArcadeArenaEndpoints,
    GamespyArcadeArenaLadders,
    GamespyArcadeArenaMembers,
    GamespyArcadeArenaTeams,
    GamespyArcadeCrashReports,
    GamespyArcadeDocuments,
    GamespyArcadeFilePublications,
    GamespyArcadeServiceFiles,
    GamespyArcadeServices,
    GamespyPtFileMirrors,
    GamespyPtFiles,
    GamespyPtSubscriptions,
)
from backends.protocols.gamespy.arcade.handlers import ArcadeHandler
from backends.protocols.gamespy.arcade.requests import ArcadeRequest
from backends.protocols.gamespy.presence_connection_manager import tickets
from core.contracts.gateway import Request
from core.settings import runtime_options
from tests.integration.support.protocol_helpers import in_session

handle = in_session(ArcadeHandler, ArcadeRequest)


_INDEX = "/software/services/index.aspx"
_CLUB = "/software/chatclubs/club.aspx"


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "disposable PostgreSQL"
)
class ArcadeTests(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(Session(get_engine()))

    def send(
        self,
        path: str,
        *,
        host: str = "www.gamespyarcade.com",
        body: bytes | None = None,
        mime: str = "",
        **params,
    ):
        return handle(
            self.db,
            Request(
                method="POST" if body is not None else "GET",
                path=path,
                query=urlencode(params),
                headers={"host": host, "content-type": mime},
                body=body or b"",
            ),
        )

    def account(self):
        self.password = secrets.token_hex(12)
        self.md5 = hashlib.md5(
            self.password.encode(), usedforsecurity=False
        ).hexdigest()
        self.uid = self.db.execute(
            pg.insert(Users)
            .values(
                {
                    "email": "arcade@example.invalid",
                    "password": sa.bindparam("p_secret"),
                }
            )
            .returning(Users.id)
            .execution_options(dml_strategy="orm"),
            {"p_secret": self.md5},
        ).scalar_one()
        self.pid = self.db.execute(
            pg.insert(Profiles)
            .values({"user_id": sa.bindparam("p_uid"), "nick": "Player"})
            .returning(Profiles.id)
            .execution_options(dml_strategy="orm"),
            {"p_uid": self.uid},
        ).scalar_one()
        self.auth = {"pid": self.pid, "uid": self.uid, "ppass": self.password}

    def catalog(self):
        self.db.execute(
            pg.insert(GamespyArcadeServices)
            .values(
                {
                    "key": "demo",
                    "detection_modified": 10,
                    "definition_modified": 20,
                    "files_modified": 30,
                    "product_ids": [1],
                    "distribution_ids": [2],
                    "feature_ids": ["PLUS"],
                    "detection": sa.cast(
                        sa.type_coerce(sa.bindparam("p_detect"), sa.Text), pg.JSONB
                    ),
                    "definition": sa.cast(
                        sa.type_coerce(sa.bindparam("p_full"), sa.Text), pg.JSONB
                    ),
                    "file_set_version": 42,
                }
            )
            .execution_options(dml_strategy="orm"),
            {
                "p_detect": json.dumps(
                    [
                        {"key": "commonname", "value": "Café"},
                        {"key": "nibid", "value": "123"},
                    ]
                ),
                "p_full": json.dumps(
                    [
                        {"key": "fullname", "value": "Demo™"},
                        {"key": "rsrcvers", "value": "7"},
                    ]
                ),
            },
        )
        self.db.execute(
            pg.insert(GamespyArcadeServiceFiles)
            .values(
                {
                    "service_key": "demo",
                    "name": "icon.bin",
                    "md5": hashlib.md5(b"\0\xff", usedforsecurity=False).hexdigest(),
                    "mandatory": 2,
                    "download_time": 3,
                    "body": sa.bindparam("p_body"),
                }
            )
            .execution_options(dml_strategy="orm"),
            {"p_body": b"\0\xff"},
        )

    def test_catalog(self):
        self.catalog()
        self.assertEqual(self.send("/software/downtime.txt").body, b"_")
        self.assertEqual(self.send(_INDEX).body, b"")
        result = self.send(_INDEX, productid=1, distid=2, featureids="guest,plus")
        self.assertIn("attachment", result.headers["content-disposition"])
        self.assertEqual(result.body, b"demo - 10 20 30\n")
        self.assertEqual(
            self.send(
                _INDEX, since=30, productid=1, distid=2, featureids="guest,plus"
            ).body,
            b"",
        )
        self.assertEqual(
            self.send(
                _INDEX, mode="detect", productid=1, distid=2, featureids="guest,plus"
            ).body,
            b"[demo]\ndmt=10\ncommonname=Caf\xe9\nnibid=123\n",
        )
        self.assertEqual(
            self.send(_INDEX, mode="full", services="DEMO\\demo\\missing").body,
            b"[demo]\nfpmt=20\nfullname=Demo\x99\nrsrcvers=7\n",
        )
        digest = hashlib.md5(b"\0\xff", usedforsecurity=False).hexdigest()
        self.assertEqual(
            self.send(_INDEX, mode="files", services="demo").body,
            f"[demo]\nfmt=30\nfsvid=42\nicon.bin=2\\3\\{digest}\n".encode(),
        )
        self.assertEqual(
            self.send("/software/services/resource.ver").body,
            b"[demo]\r\nrsrcvers=7\r\n",
        )
        self.assertIn(
            b"mand=2\r\ndltime=3\r\nwritefail=0\r\nsize=2\r\n",
            self.send("/software/services/Demo/rsrc2.dir").body,
        )
        self.assertEqual(
            self.send("/software/services/demo/42/ICON.bin").body, b"\0\xff"
        )
        self.assertEqual(self.send("/software/services/demo/3/icon.bin").status, 404)
        self.assertEqual(self.send(_INDEX, mode="unknown").status, 400)

    def test_search_and_host_scoping(self):
        self.catalog()
        self.assertEqual(self.send("/ws/search").status, 404)
        response = self.send(
            "/ws/search",
            host="gws.ign.com:8110",
            google_q="Demo",
            google_num=2,
            callback="other",
        )
        self.assertTrue(response.body.startswith(b"callback.success("))
        payload = json.loads(
            response.body.removeprefix(b"callback.success(").removesuffix(b");\r\n")
        )
        self.assertEqual(payload["GSP"]["RES"]["R"][0]["T"], "Demo™")
        self.assertEqual(
            self.send("/software/gamenews.asp", Game="DEMO").headers["location"],
            "http://games.gamespy.com/123/",
        )
        self.assertEqual(
            self.send(
                "/redir.aspx", host="login.gamespyid.com", to="https://evil.invalid/"
            ).headers["location"],
            "http://www.gamespyarcade.com/software/arcadedaily/",
        )

    def test_document_variants(self):
        self.db.execute(
            pg.insert(GamespyArcadeDocuments)
            .values(
                [
                    {
                        "host": "site.invalid",
                        "path": "/Sample",
                        "query": "",
                        "content_type": "text/plain",
                        "body": b"past",
                    },
                    {
                        "host": "site.invalid",
                        "path": "/Sample",
                        "query": "",
                        "content_type": "text/plain",
                        "body": b"latest",
                    },
                    {
                        "host": "site.invalid",
                        "path": "/Sample",
                        "query": "a=1",
                        "content_type": "text/plain",
                        "body": b"variant",
                    },
                ]
            )
            .execution_options(dml_strategy="orm")
        )
        self.assertEqual(self.send("/Sample").status, 404)
        self.assertEqual(self.send("/SAMPLE/", host="site.invalid").body, b"latest")
        self.assertEqual(
            self.send("/Sample", host="site.invalid", a=1).body, b"variant"
        )
        self.assertEqual(self.send("/Sample", host="site.invalid", a=2).body, b"latest")
        self.db.execute(
            pg.insert(GamespyArcadeDocuments)
            .values(
                {
                    "host": "site.invalid",
                    "path": "/sample/",
                    "content_type": "text/plain",
                    "body": b"other",
                }
            )
            .execution_options(dml_strategy="orm")
        )
        self.assertEqual(self.send("/SAMPLE/", host="site.invalid").status, 404)
        self.assertEqual(self.send("/sample/", host="site.invalid").body, b"other")

    def test_download_aliases(self):
        self.account()
        self.db.execute(
            pg.insert(GamespyPtFiles)
            .values(
                {
                    "file_id": 1,
                    "gamename": "demo",
                    "description": "Demo",
                    "size": "100 KB",
                }
            )
            .execution_options(dml_strategy="orm")
        )
        self.db.execute(
            pg.insert(GamespyPtFileMirrors)
            .values(
                {
                    "file_id": 1,
                    "gamename": "demo",
                    "display_order": 1,
                    "name": "CDN",
                    "url": "https://example.invalid/demo",
                }
            )
            .execution_options(dml_strategy="orm")
        )
        self.assertEqual(self.send("/download.aspx", f=1).status, 404)
        self.db.execute(
            pg.insert(GamespyArcadeFilePublications)
            .values(
                {
                    "file_id": 1,
                    "gamename": "demo",
                    "title": "Demo",
                }
            )
            .execution_options(dml_strategy="orm")
        )
        self.assertEqual(
            self.send("/download.aspx", f=1).headers["location"],
            "https://example.invalid/demo",
        )
        self.assertEqual(
            self.send("/dlfileraw.asp", file=1, gamename="demo").body,
            b"Demo\r\n100 KB\r\nCDN\thttps://example.invalid/demo\r\n",
        )
        self.assertEqual(
            self.send("/demospy/upatch.asp", file=1, **self.auth).status, 302
        )
        self.assertEqual(
            self.send(
                "/demospy/upatch.asp", file=1, **{**self.auth, "uid": 999}
            ).status,
            403,
        )

    def test_features_and_rooms(self):
        self.account()
        self.enterContext(
            patch.dict(
                runtime_options,
                {"UNISPY_ARCADE_ROOM_KEY": Fernet.generate_key().decode()},
            )
        )
        params = {"pid": self.pid, "passmd5": self.md5}
        self.assertTrue(
            self.send(_CLUB, cmd="create", title="Room", **params).body.startswith(
                b"ERR_NOTSUB"
            )
        )
        self.db.execute(
            pg.insert(GamespyPtSubscriptions)
            .values(
                {
                    "user_id": sa.bindparam("p_uid"),
                    "tier": 1,
                    "capabilities": ["arcade.user_rooms.create"],
                    "feature_ids": [1, 2],
                    "server_feature_ids": [2],
                }
            )
            .execution_options(dml_strategy="orm"),
            {"p_uid": self.uid},
        )
        xml = self.send(
            "/users/features.asmx/GetFeatures", userid=self.uid, gameservers=1
        ).body
        self.assertIn(b"<FeatureID>2</FeatureID>", xml)
        self.assertNotIn(b"<FeatureID>1</FeatureID>", xml)
        result = self.send(_CLUB, cmd="create", title="Room", privpw="owner", **params)
        self.assertTrue(result.body.startswith(b"OK_CREATE\\#gsp!cc_"))
        params["chan"] = result.body.decode().split("\\")[1]
        self.assertEqual(
            self.send(_CLUB, cmd="getpw", **params).body, b"OK_GETPW\\owner"
        )
        self.assertNotEqual(
            bytes(
                self.db.execute(
                    sa.select(CommonArcadeChatclubs.private_password).select_from(
                        CommonArcadeChatclubs
                    )
                ).scalar_one()
            ),
            b"owner",
        )
        self.assertTrue(
            self.send(_CLUB, cmd="modify", title="Second", **params).body.startswith(
                b"OK_MODIFY"
            )
        )
        self.assertEqual(
            self.send(_CLUB, cmd="getdesc", **params).body, b"OK_GETDESC\\Second"
        )
        self.assertEqual(self.send(_CLUB, cmd="destroy", **params).body, b"OK_DESTROY")

    def test_chatclub_owner_limits_and_shared_directory(self):
        self.account()
        self.db.execute(
            pg.insert(GamespyPtSubscriptions)
            .values(
                {
                    "user_id": sa.bindparam("p_uid"),
                    "tier": 1,
                    "capabilities": ["arcade.user_rooms.create"],
                    "feature_ids": [1, 2],
                    "server_feature_ids": [2],
                }
            )
            .execution_options(dml_strategy="orm"),
            {"p_uid": self.uid},
        )
        params = {"pid": self.pid, "passmd5": self.md5}
        created = self.send(_CLUB, cmd="create", title="First", **params).body
        channel = created.decode().split("\\")[1]
        self.assertEqual(
            self.db.scalar(
                sa.select(CommonChatChannels.title)
                .select_from(CommonChatChannels)
                .where(
                    sa.and_(
                        (CommonChatChannels.protocol == sa.literal("arcade")),
                        (CommonChatChannels.application == sa.literal("chatclub")),
                        (CommonChatChannels.channel_id == sa.bindparam("channel")),
                    )
                ),
                {"channel": channel},
            ),
            "First",
        )
        self.assertTrue(
            self.send(_CLUB, cmd="create", title="FIRST", **params).body.startswith(
                b"ERR_TITLEINUSE"
            )
        )
        other = self.db.scalar(
            pg.insert(Profiles)
            .values({"user_id": sa.bindparam("p_uid"), "nick": "Second"})
            .returning(Profiles.id)
            .execution_options(dml_strategy="orm"),
            {"p_uid": self.uid},
        )
        for cmd in ("getpw", "getdesc", "destroy", "modify"):
            self.assertTrue(
                self.send(
                    _CLUB,
                    cmd=cmd,
                    chan=channel,
                    title="Other",
                    pid=other,
                    passmd5=self.md5,
                ).body.startswith(b"ERR_NOTOWNER")
            )
        for i in range(4):
            self.assertTrue(
                self.send(
                    _CLUB, cmd="create", title=f"Room{i}", **params
                ).body.startswith(b"OK_CREATE")
            )
        self.assertTrue(
            self.send(_CLUB, cmd="create", title="Sixth", **params).body.startswith(
                b"ERR_CLUBLIMIT"
            )
        )
        self.assertEqual(
            self.send(_CLUB, cmd="destroy", chan=channel.lower(), **params).body,
            b"OK_DESTROY",
        )
        self.assertTrue(
            self.send(_CLUB, cmd="create", title="Sixth", **params).body.startswith(
                b"OK_CREATE"
            )
        )

    def test_binary_media(self):
        self.account()
        path = f"{self.pid // 1000000}/{self.pid // 1000 % 1000}/{self.pid % 1000}"
        post = "/software/imglib/userfilepost.asp"
        self.assertEqual(
            self.send(
                post, fname="icon.bin", body=b"data=%00%FF+%2B", **self.auth
            ).body,
            b"GSIOK",
        )
        self.assertEqual(
            self.send(f"/software/imglib/userfiles/{path}/icon.bin").body, b"\0\xff +"
        )
        self.assertTrue(
            self.send(
                post, fname="../icon", body=b"data=x", **self.auth
            ).body.startswith(b"GSIERR")
        )
        source = io.BytesIO()
        Image.new("RGB", (20, 16), "green").save(source, format="PNG")
        body = (
            b'--xyz\r\nContent-Disposition: form-data; name="FILE1"; filename="x.png"\r\n\r\n'
            + source.getvalue()
            + b"\r\n--xyz--\r\n"
        )
        post_params = {
            "body": body,
            "mime": "multipart/form-data; boundary=xyz",
            "picnum": 7,
            **self.auth,
        }
        self.assertIn(
            b"incorrect image dimensions",
            self.send("/software/imglib/ppost.asp", **post_params).body,
        )
        self.assertEqual(
            self.send("/software/imglib/ippost.asp", **post_params).body, b"GSIOK"
        )
        icon = self.send(f"/software/imglib/icons/user/{path}/00007.jpg")
        self.assertEqual(Image.open(io.BytesIO(icon.body)).size, (20, 16))

    def test_crash_report(self):
        self.assertEqual(
            self.send("/crashupload.aspx", body=b"\0\xff", ProductID=12).body,
            b"<Close />",
        )
        self.assertEqual(
            self.send("/crashupload.aspx", body=b"x", Module="\r").status, 400
        )
        data = self.db.execute(
            sa.select(GamespyArcadeCrashReports.body).select_from(
                GamespyArcadeCrashReports
            )
        ).scalar_one()
        self.assertEqual(bytes(data), b"\0\xff")

    def test_arena(self):
        host = "demo.arenasdk.gamespy.com"
        self.db.execute(
            pg.insert(GamespyArcadeArenaLadders)
            .values(
                [
                    {"ladder_id": 1, "title": "A"},
                    {"ladder_id": 2, "title": "B"},
                ]
            )
            .execution_options(dml_strategy="orm")
        )
        self.db.execute(
            pg.insert(GamespyArcadeArenaEndpoints)
            .values(
                [
                    {"host": sa.bindparam("p_host"), "ladder_id": 1},
                    {"host": sa.bindparam("p_host"), "ladder_id": 2},
                ]
            )
            .execution_options(dml_strategy="orm"),
            {"p_host": host},
        )
        self.db.execute(
            pg.insert(GamespyArcadeArenaTeams)
            .values(
                [
                    {
                        "team_id": 1,
                        "ladder_id": 1,
                        "owner_profileid": 1,
                        "title": "one",
                        "rating": 4,
                    },
                    {
                        "team_id": 2,
                        "ladder_id": 1,
                        "owner_profileid": 2,
                        "title": "two",
                        "rating": 8,
                    },
                    {
                        "team_id": 3,
                        "ladder_id": 2,
                        "owner_profileid": 3,
                        "title": "three",
                        "rating": 1,
                    },
                ]
            )
            .execution_options(dml_strategy="orm")
        )
        self.db.execute(
            pg.insert(GamespyArcadeArenaMembers)
            .values({"team_id": 3, "profileid": 1})
            .execution_options(dml_strategy="orm")
        )
        self.assertEqual(
            self.send("/ladderstats.sdk", host=host, ladderid=1, action="COUNT").body,
            b"2",
        )
        self.assertEqual(
            self.send("/ladderrank.sdk", host=host, ladderid="1,2", profileid=1).body,
            b"2,1",
        )
        self.assertEqual(
            self.send("/ladderrank.sdk", host=host, ladderid="1,2", profileid=2).status,
            404,
        )
        self.assertEqual(
            self.send(
                "/search/", host="arena.gamespy.com", body=b"googleSearchText=demo"
            ).status,
            302,
        )

    def test_atlas_and_private_ra3(self):
        self.account()
        path = "/GetPlayerLadderRatings.aspx"
        host = "redalert3services.gamespy.com"
        self.enterContext(
            patch.dict(runtime_options, {"UNISPY_ARCADE_RA3_RATINGS": "off"})
        )
        self.db.execute(
            pg.insert(GamespyArcadeDocuments)
            .values(
                {
                    "host": sa.bindparam("p_host"),
                    "path": sa.bindparam("p_path"),
                    "content_type": "text/plain",
                    "body": b"archive",
                }
            )
            .execution_options(dml_strategy="orm"),
            {"p_host": host, "p_path": path},
        )
        self.assertEqual(self.send(path, host=host).status, 404)
        runtime_options["UNISPY_ARCADE_RA3_RATINGS"] = "1"
        self.assertEqual(self.send(path, gp="invalid", host=host).status, 401)
        self.assertEqual(self.send(path, gp="invalid").status, 404)
        token = secrets.token_urlsafe(16) + "__"
        tickets.save(token, self.pid, self.db, ttl=60)
        self.db.execute(
            pg.insert(Games)
            .values(
                {
                    "game_id": 918899,
                    "game_name": "redalert3pc",
                    "description": "Example",
                }
            )
            .execution_options(dml_strategy="orm")
        )
        self.db.execute(
            pg.insert(AtlasStatistic)
            .values(
                [
                    {
                        "game_id": 918899,
                        "version": 5,
                        "category": "Ranked_1v1",
                        "scope": "Player",
                        "owner_id": sa.bindparam("p_pid"),
                        "rating": 1005,
                    },
                    {
                        "game_id": 918899,
                        "version": 5,
                        "category": "Ranked_1v1",
                        "scope": "Player",
                        "owner_id": sa.bindparam("p_other"),
                        "rating": 1100,
                    },
                    {
                        "game_id": 918899,
                        "version": 6,
                        "category": "Ranked_2v2",
                        "scope": "Player",
                        "owner_id": sa.bindparam("p_pid"),
                        "rating": 1050,
                    },
                ]
            )
            .execution_options(dml_strategy="orm"),
            {"p_pid": self.pid, "p_other": self.pid + 1},
        )
        response = self.send(path, gp=token, host=host)
        self.assertEqual(response.body, b"58938,-1,2,1005,58940,-1,-1,-1")
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.db.execute(
            pg.insert(GamespyArcadeArenaLadders)
            .values({"ladder_id": 9, "title": "ranked"})
            .execution_options(dml_strategy="orm")
        )
        self.db.execute(
            pg.insert(GamespyArcadeArenaEndpoints)
            .values(
                {
                    "host": "demo.arenasdk.gamespy.com",
                    "ladder_id": 9,
                    "atlas_game_id": 918899,
                    "atlas_version": 5,
                    "atlas_category": "Ranked_1v1",
                }
            )
            .execution_options(dml_strategy="orm")
        )
        self.assertEqual(
            self.send(
                "/ladderrank.sdk",
                host="demo.arenasdk.gamespy.com",
                ladderid="9,9",
                profileid=self.pid,
            ).body,
            b"2,2",
        )
        tickets.revoke(token, self.db)
        self.assertEqual(self.send(path, gp=token, host=host).status, 401)

    def test_live_templates(self):
        path = "/software/launch/countgames.js"
        self.db.execute(
            pg.insert(Games)
            .values(
                {
                    "game_id": 918900,
                    "game_name": "arcadelive",
                    "description": "Test",
                }
            )
            .execution_options(dml_strategy="orm")
        )
        self.db.execute(
            pg.insert(GamespyArcadeDocuments)
            .values(
                [
                    {
                        "host": "launch.gamespyarcade.com",
                        "path": sa.bindparam("p_path"),
                        "content_type": "text/javascript",
                        "body": sa.bindparam("p_js"),
                    },
                    {
                        "host": "arena.gamespy.com",
                        "path": "/search/",
                        "content_type": "text/html",
                        "body": sa.bindparam("p_html"),
                    },
                    {
                        "host": "gamespyarcade.com",
                        "path": "/start",
                        "content_type": "text/html",
                        "body": sa.bindparam("p_start"),
                    },
                ]
            )
            .execution_options(dml_strategy="orm"),
            {
                "p_path": path,
                "p_js": b'["First","arcadelive",123]\r\n["Other","none",8]\r\n',
                "p_html": b'<input type="hidden" value="" id="gSearchText" name="gSearchText" />',
                "p_start": b"arcadescript{gsalocal}:register",
            },
        )
        self.db.execute(
            pg.insert(GameServerCaches)
            .values(
                {
                    "server_id": "00000000-0000-0000-0000-000000000001",
                    "host_ip_address": "192.0.2.1",
                    "game_name": "arcadelive",
                    "query_report_port": 1000,
                    "status": sa.literal(0),
                    "data": sa.cast(
                        sa.type_coerce(sa.bindparam("p_data"), sa.Text), pg.JSONB
                    ),
                    "available": sa.true(),
                }
            )
            .execution_options(dml_strategy="orm"),
            {"p_data": json.dumps({"numplayers": "3"})},
        )
        counts = self.send(path, host="launch.gamespyarcade.com")
        self.assertEqual(
            counts.body, b'["First","arcadelive",3]\r\n["Other","none",0]\r\n'
        )
        self.assertEqual(self.send("/start").body, b"arcadescript:register")
        result = self.send(
            "/search/search_result.aspx", host="arena.gamespy.com", q='<x"'
        )
        self.assertIn(b'value="&lt;x&quot;"', result.body)
