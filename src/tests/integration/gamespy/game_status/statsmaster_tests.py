from frontends.verification.operations import player_proof

"""GameStats native SDK fixtures and database-backed processor lifecycle."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from backends.library.database.pg_orm import (
    GameStatusSnapShot,
    Profiles,
    StatsProcessor,
    StatsScore,
    Users,
    get_engine,
)
from backends.protocols.gamespy.game_status import statsmaster as sm
from backends.protocols.gamespy.game_status.data import save_snapshot
from backends.protocols.gamespy.game_status.handlers import AuthGameHandler
from backends.protocols.gamespy.game_status.requests import AuthGameRequest as Envelope
from core.contracts.base import ClientInfo
from core.contracts.game_status.exceptions import GSException
from core.settings import runtime_options
from frontends.gamespy.protocols.game_status.applications.client import Client
from frontends.gamespy.protocols.game_status.applications.client import (
    ClientInfo as GameInfo,
)
from frontends.gamespy.protocols.game_status.contracts.requests import (
    AuthGameRequest,
    NewGameRequest,
    UpdateGameRequest,
    game_proof,
)


def render_text(*args):
    from frontends.gamespy.protocols.game_status.applications.web import (
        render_page,
        statistics_query,
    )

    page = sm.render(args[0], **statistics_query(*args[1:]))
    return render_page(page) if page is not None else None


class WireTests(unittest.TestCase):
    def test_challenge_field_has_encrypted_terminator(self):
        client = Client.__new__(Client)
        client.is_log_raw = True
        client.logger = Mock()
        client._log_prefix = ""
        client.info = GameInfo()
        client.connection = Mock()
        client._send_challenge()
        frame = client.connection.send.call_args.args[0]
        assert client.crypto
        self.assertEqual(
            client.crypto.decrypt(frame),
            f"\\challenge\\{client.info.challenge}\\\\final\\".encode(),
        )
        self.assertEqual(len(frame), 39)
        self.assertEqual(
            game_proof("0" * 20, "HA6zkS"), "155f43094174ff92a2f50ee6224b94cf"
        )


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "disposable PostgreSQL only"
)
class ProcessorTests(unittest.TestCase):
    def setUp(self):
        self.db = Session(get_engine())
        self.addCleanup(self.db.close)
        self.players = []
        for _ in range(2):
            name = uuid4().hex[:12]
            user = Users(email=name + "@example.test", password="pw")
            self.db.add(user)
            self.db.flush()
            profile = Profiles(user_id=user.id, nick=name)
            self.db.add(profile)
            self.db.flush()
            self.players.append(profile.id)
        self.a, self.b = self.players

    def test_enabled_catalog_game_and_invalid_response(self):
        req = AuthGameRequest.gs_parse(
            "\\auth\\\\gamename\\gmtest\\response\\155f43094174ff92a2f50ee6224b94cf\\port\\25000\\id\\1\\final\\"
        )
        bad = req.model_copy(deep=True)
        req.verify_challenge("0" * 20)
        data = Envelope(
            info=ClientInfo(server_id=uuid4(), client_ip="127.0.0.1", client_port=1234),
            data=req,
        )
        handler = AuthGameHandler(data)
        handler.handle()
        self.assertGreater(int(handler.response.result.session_key), 0)
        with self.assertRaises(GSException):
            bad.verify_challenge("1" * 20)

    def submit(self, game, times, extra="", done=True, stream=None):
        stream = stream or uuid4().hex
        start = NewGameRequest.gs_parse("\\newgame\\\\connid\\7\\sesskey\\123\\final\\")
        start.stream_id = stream
        start.game_name = game
        save_snapshot(self.db, start)
        fields = ["event", "1"]
        for i, t in enumerate(times):
            fields.extend(
                [
                    f"pid_{i}",
                    str(self.players[i]),
                    f"time_{i}",
                    str(t),
                    f"auth_{i}",
                    player_proof(7 ^ 0x38F371E6, "pw"),
                ]
            )
        snapshot = "\x01" + "\x01".join(fields) + extra
        with patch("frontends.verification.local.credential", return_value="pw"):
            update = UpdateGameRequest.gs_parse(
                f"\\updgame\\\\sesskey\\123\\connid\\7\\done\\{int(done)}\\gamedata\\{snapshot}\\final\\"
            )
        update.stream_id = stream
        update.game_name = game
        save_snapshot(self.db, update)
        self.db.flush()
        return self.db.scalars(
            select(GameStatusSnapShot).where(
                GameStatusSnapShot.game_data["stream"].astext == stream
            )
        ).one()

    def test_track_final_only_and_repeat(self):
        game = "st_highscore"
        stream = uuid4().hex
        self.submit(game, [500], done=False, stream=stream)
        self.assertEqual(render_text(self.db, game, "top_1.txt"), "0")
        self.submit(game, [10000], stream=stream)
        self.submit(game, [100], stream=stream)
        self.submit(game, [12000])
        self.assertEqual(render_text(self.db, game, "top_1.txt"), "10000")
        self.assertEqual(
            render_text(self.db, game, "playertimes.asp", str(self.a)), "10000\n0\n0\n"
        )
        score = self.db.get(StatsScore, (game, 1, self.a))
        assert score
        self.assertEqual(score.values_json["played"], 2)
        self.assertIsNone(render_text(self.db, game, "playerratings.asp"))
        self.assertEqual(render_text(self.db, game, "playertimes.asp", "-1"), "")

    def test_invalid_inputs_do_not_change_rank(self):
        game = "st_rank"
        for times, extra in [([1], ""), ([1, 2], "\x01event\x012"), ([0, 2], "")]:
            self.assertEqual(
                self.submit(game, times, extra).game_data["stats"], "rejected"
            )
        self.players[1] = self.a
        self.assertEqual(self.submit(game, [1, 2]).game_data["stats"], "rejected")
        self.players[1] = self.b
        user = self.db.get(Profiles, self.a)
        assert user
        owner = self.db.get(Users, user.user_id)
        assert owner
        owner.password = "not-the-proof-secret"
        self.assertEqual(
            self.submit(game, [1, 2], f"\x01id_0\x01{self.b}").game_data["stats"],
            "rejected",
        )
        self.assertIsNone(self.db.get(StatsScore, (game, 0, self.a)))

    def test_credential_rotation_does_not_rewrite_match_history(self):
        game = "st_highscore"
        profile = self.db.get(Profiles, self.a)
        assert profile
        owner = self.db.get(Users, profile.user_id)
        assert owner
        owner.password = "gp-verifier"
        with TemporaryDirectory() as directory:
            path = Path(directory) / "keys.json"
            path.write_text(json.dumps({str(self.a): "pw"}))
            with patch.dict(runtime_options, UNISPY_GAMESTATS_KEYS_FILE=str(path)):
                first = self.submit(game, [100])
                self.assertEqual(first.game_data["stats"], "processed")
                self.assertNotIn("auth_0", first.game_data["verified"])
        second = self.submit(game, [10])
        self.assertEqual(second.game_data["stats"], "rejected")
        owner.password = "pw"
        self.assertEqual(sm.rebuild(self.db, game), 1)
        self.assertEqual(render_text(self.db, game, "top_1.txt"), "100")

    def test_malformed_history_and_legacy_connid_not_scored(self):
        for meta in ({"done": True}, {"done": True, "snapshot": "\x01pid_0\x011"}):
            row = GameStatusSnapShot(
                game_name="st_highscore",
                connection_id=0,
                session_key="3",
                game_data=meta,
            )
            self.db.add(row)
            sm.process(self.db, row)
            self.assertEqual(row.game_data["stats"], "rejected")
        self.assertEqual(sm.rebuild(self.db, "st_highscore"), 0)

    def test_multitrack_pause_preview_and_rebuild(self):
        game = "st_rank"
        cfg = self.db.get(StatsProcessor, game)
        assert cfg
        cfg.enabled = False
        first = self.submit(game, [10000, 12000])
        self.assertEqual(first.game_data["stats"], "pending")
        self.assertIsNone(render_text(self.db, game, "playerratings.asp", str(self.a)))
        preview = self.db.begin_nested()
        cfg.enabled = True
        self.assertEqual(sm.rebuild(self.db, game), 1)
        preview.rollback()
        self.assertIsNone(self.db.get(StatsScore, (game, 0, self.a)))
        cfg.enabled = True
        self.assertEqual(sm.rebuild(self.db, game), 1)
        self.submit(game, [10000, 12000])

        def ratings():
            return [
                render_text(self.db, game, "playerratings.asp", str(p))
                for p in self.players
            ]

        self.assertEqual(
            ratings(), ["1431\n1431\n1400\n1400\n", "1369\n1369\n1400\n1400\n"]
        )
        self.assertEqual(sm.rebuild(self.db, game, exclude=first.id), 1)
        self.assertEqual(ratings()[0], "1416\n1416\n1400\n1400\n")
        self.assertEqual(sm.rebuild(self.db, game, restore=first.id), 2)
        self.assertEqual(ratings()[0], "1431\n1431\n1400\n1400\n")
