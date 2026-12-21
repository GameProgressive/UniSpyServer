from core.settings import runtime_options
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.library.database.gamespy import Games, Profiles, Users
from backends.library.database.sake_files import SakeFile
from backends.protocols.gamespy.web_services import sake_files as storage
from backends.protocols.gamespy.web_services.data import issue_session
from backends.routers.gamespy import sake_files as api
from core.configs import CONFIG
from core.contracts.web_services.sake_files import FileRequest, FileResult
from frontends.gamespy.protocols.web_services.applications import sake_files as wire
from frontends.tests.gamespy.web_services.sake.sake_files_fixtures import (
    _BYTES,
    _DOWNLOAD,
    _HEADERS,
    _UPLOAD,
    FileHttpCase,
    multipart,
)


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "requires disposable PostgreSQL"
)
class FileStorageTests(FileHttpCase):
    def setUp(self):
        super().setUp()
        conn = get_engine().connect()
        self.addCleanup(conn.close)
        self.addCleanup(conn.begin().rollback)
        self.db = Session(conn)
        self.addCleanup(self.db.close)
        name = uuid4().hex[:12]
        user = Users(email=name + "@example.test", password="test")
        self.db.add(user)
        self.db.flush()
        owner = Profiles(user_id=user.id, nick=name)
        other = Profiles(user_id=user.id, nick=name + "b")
        self.db.add_all(
            [
                owner,
                other,
                Games(game_id=432101, game_name=name, description="Other game"),
            ]
        )
        self.db.flush()
        self.owner = owner.id
        self.other = other.id
        self.path = f"{_UPLOAD}?gameid=1&pid={owner.id}"
        self.token = issue_session(self.db, 1, self.owner, uuid4().hex)
        app = FastAPI()
        app.include_router(api.router)
        client = TestClient(app)
        self.addCleanup(client.close)

        def forward(url, json):
            self.assertEqual(url, CONFIG.frontend.backend.http_url + wire.FILE_PATH)
            return client.post(wire.FILE_PATH, json=json)

        self.enterContext(
            patch(
                "backends.library.abstractions.handler_base.get_engine",
                return_value=conn,
            )
        )
        self.enterContext(patch.object(wire.backend, "post", side_effect=forward))

    def test_binary_round_trip_and_game_isolation(self):
        headers, data = self.send("POST", self.path, multipart(_BYTES), _HEADERS)
        self.assertEqual(data, b"")
        file_id = int(headers["Sake-File-Id"])
        self.assertGreater(file_id, 0)
        # The requester is a different player. Files are shared within one game.
        query = f"?fileid={file_id}&gameid=1&pid={self.other}"
        headers, data = self.send("GET", _DOWNLOAD + query)
        self.assertEqual(data, _BYTES)
        self.assertEqual(headers["Sake-File-Type"], "image/jpeg")
        self.assertEqual(
            headers["Content-Disposition"], 'attachment; filename="picture.image"'
        )
        self.send(
            "GET", _DOWNLOAD + query.replace("gameid=1", "gameid=432101"), result=4
        )
        self.send(
            "POST",
            self.path + f"&fileid={file_id}",
            multipart(b"override"),
            _HEADERS,
            status=400,
            result=3,
        )
        second, _ = self.send("POST", self.path, multipart(b"new"), _HEADERS)
        self.assertNotEqual(second["Sake-File-Id"], str(file_id))
        self.assertEqual(self.send("GET", "/" + query)[1], _BYTES)

    def test_stream_alias_and_authenticated_download(self):
        path = self.path.replace("upload.aspx", "uploadstream.aspx")
        token = {"SessionToken": self.token}
        with patch.object(storage, "REQUIRE_SESSION", True):
            headers, _ = self.send("POST", path, _BYTES, token)
            query = f"?fileid={headers['Sake-File-Id']}&gameid=1&pid={self.owner}"
            self.send("GET", _DOWNLOAD + query, status=400, result=3)
            headers, body = self.send("GET", _DOWNLOAD + query, headers=token)
            self.assertEqual(headers["Sake-File-Type"], "application/octet-stream")
            self.assertEqual(body, _BYTES)

    def test_owner_quota_and_session_checks(self):
        abuse = {"SessionToken": "invalid", **_HEADERS}
        self.send("POST", self.path, multipart(b"abc"), abuse, status=400, result=3)
        self.send(
            "POST",
            _UPLOAD + "?gameid=1&pid=2147483647",
            multipart(b"abc"),
            _HEADERS,
            status=400,
            result=3,
        )
        with (
            patch.object(storage, "REQUIRE_SESSION", True),
            patch.object(storage, "OWNER_QUOTA_BYTES", 3),
        ):
            self.send(
                "POST", self.path, multipart(b"abc"), _HEADERS, status=400, result=3
            )
            authorized = {"Sessiontoken": self.token, **_HEADERS}
            self.send(
                "POST",
                f"{_UPLOAD}?gameid=1&pid={self.other}",
                multipart(b"abc"),
                authorized,
                status=400,
                result=3,
            )
            self.send("POST", self.path, multipart(b"abc"), authorized)
            self.send(
                "POST", self.path, multipart(b"d"), authorized, status=413, result=5
            )

        self.assertEqual(
            self.db.scalars(
                select(SakeFile.payload).where(SakeFile.owner_id == self.owner)
            ).all(),
            [b"abc"],
        )


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "requires disposable PostgreSQL"
)
class FileConcurrencyTests(unittest.TestCase):
    def test_quota_is_atomic_across_uploaders(self):
        engine = get_engine()
        # Independent transactions need a committed owner.
        name = uuid4().hex[:12]
        with Session(engine) as db, db.begin():
            user = Users(email=name + "@example.test", password="test")
            db.add(user)
            db.flush()
            profile = Profiles(user_id=user.id, nick=name)
            db.add(profile)
            db.flush()
            owner, account = profile.id, user.id

        def cleanup():
            with Session(engine) as db, db.begin():
                db.execute(delete(SakeFile).where(SakeFile.owner_id == owner))
                db.execute(delete(Profiles).where(Profiles.id == owner))
                db.execute(delete(Users).where(Users.id == account))

        self.addCleanup(cleanup)
        barrier = threading.Barrier(2)
        req = FileRequest(game_id=1, profile_id=owner)

        def upload(payload):
            with Session(engine) as db, db.begin():
                barrier.wait(timeout=5)
                result, _ = storage.transfer(db, req, payload)
                return result.result

        with (
            patch.object(storage, "OWNER_QUOTA_BYTES", 3),
            ThreadPoolExecutor(2) as pool,
        ):
            results = list(pool.map(upload, (b"abc", b"def")))
        self.assertCountEqual(results, [FileResult.SUCCESS, FileResult.FILE_TOO_LARGE])
