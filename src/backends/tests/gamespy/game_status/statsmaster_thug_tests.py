"""Statsmaster fixtures from the THUG and THUG2 processors."""

from core.settings import runtime_options
from unittest import TestCase, skipUnless
from unittest.mock import Mock
from uuid import uuid4

from sqlalchemy.orm import Session

from backends.library.database.gamespy import GameStatusSnapShot, Profiles, Users
from backends.library.database.pg_orm import get_engine
from backends.protocols.gamespy.game_status import statsmaster, thug

DAY = 20_000
REPORT = {
    "done": "1",
    "gametypecrc": str(0x30C2FFA3),
    "mapcrc": str(4140311252 - 2**32),
    "highscore": "0",
    "timelimit": "120",
    "pid_0": "21",
    "id_0": "21",
    "player_0": "café",
    "score_0": "1000",
    "combo_0": "400",
}


class ThugTests(TestCase):
    def setUp(self):
        self.rows: thug.Rows = {}

    def load(self, pid, category):
        return self.rows.setdefault((pid, category), {})

    def test_two_games_and_all_published_pages(self):
        for package, prefix, levels, crc in (
            ("thug", "", 12, 4140311252),
            ("thug2", "THUG2", 15, 1435058265),
        ):
            with self.subTest(package=package):
                self.rows.clear()
                first = REPORT if package == "thug" else dict(REPORT, mapcrc=str(crc))
                thug.process(package, first, DAY, self.load)
                second = dict(first, score_0="900", combo_0="500")
                thug.process(package, second, DAY, self.load)
                self.assertEqual(
                    thug.persistent(package, self.rows, 21, 0),
                    {prefix + "Rating": 202},
                )
                self.assertEqual(
                    thug.persistent(package, self.rows, 21, 1),
                    {prefix + "HighScore": 1000, prefix + "HighCombo": 500},
                )
                self.assertEqual(thug.persistent(package, self.rows, 21, DAY), {})
                self.assertEqual(
                    thug.render(package, self.rows, DAY, "ratings.txt"),
                    "1000:202:café\n",
                )
                for kind, value in (("hs", 1000), ("bc", 500)):
                    for suffix in ("at", "mo"):
                        output = thug.render(
                            package, self.rows, DAY, f"{kind}_{suffix}.txt"
                        )
                        assert output is not None
                        self.assertEqual(output.count("Level:"), levels)
                        date = "9/27/2024\n" if suffix == "mo" else ""
                        self.assertTrue(
                            output.startswith(f"{date}Level:{crc}\n{value}:202:café\n")
                        )
                self.assertIsNone(thug.render(package, self.rows, DAY, "other.txt"))

    def test_reject_whole_report_before_loading(self):
        load = Mock()
        for patch in (
            {"highscore": "1"},
            {"mapcrc": "0"},
            {"gametypecrc": "4294967296"},
            {"maxplayers": "9"},
            {"timelimit": "-1"},
            {"maxplayers": "1", "pid_1": "0"},
            {"score_0": "1000junk"},
            {"combo_0": "2147483648"},
            {"pid_0": "0"},
            {"id_0": "22"},
            {"id_0": ""},
            {"player_0": "name\ninjected"},
            {"player_0": "n" * 256},
            {"pid_1": "22", "score_1": "1", "combo_1": "2"},
            {"pid_1": "21", "id_1": "21", "score_1": "1", "combo_1": "2"},
        ):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                thug.process("thug", REPORT | patch, DAY, load)
        for key in ("pid_0", "id_0", "score_0", "combo_0", "highscore", "timelimit"):
            with self.subTest(missing=key), self.assertRaises(ValueError):
                thug.process(
                    "thug", {k: v for k, v in REPORT.items() if k != key}, DAY, load
                )
        thug.process("thug", dict(REPORT, done="0"), DAY, load)
        thug.process("thug", dict(REPORT, gametypecrc=str(0xEC200EAA)), DAY, load)
        load.assert_not_called()

    def test_score_eligibility_and_day_boundary(self):
        thug.process("thug", REPORT, DAY - 7, self.load)
        # Only the two-minute Trick Attack counts towards HighScore.
        short_game = dict(
            REPORT, timelimit="90", score_0="9999", combo_0="600", player_0="New"
        )
        thug.process("thug", short_game, DAY, self.load)
        self.assertEqual(
            thug.persistent("thug", self.rows, 21, 1),
            {"HighScore": 1000, "HighCombo": 600},
        )
        self.assertIn(
            "1000:202:café\n", thug.render("thug", self.rows, DAY, "hs_at.txt") or ""
        )
        self.assertNotIn(
            "1000:", thug.render("thug", self.rows, DAY, "hs_mo.txt") or ""
        )
        self.assertIn(
            "600:202:New\n", thug.render("thug", self.rows, DAY, "bc_mo.txt") or ""
        )

    def test_guest_default_name_and_game_exclusive_modes(self):
        fields = dict(REPORT, pid_1="0", player_1="Guest", score_0="1", combo_0="0")
        del fields["player_0"]
        thug.process("thug", fields, DAY, self.load)
        self.assertEqual(thug.persistent("thug", self.rows, 21, 1), {})
        self.assertEqual(
            thug.render("thug", self.rows, DAY, "ratings.txt"), "1:101:Pro-Skater\n"
        )
        self.rows.clear()
        for mode in (0x10F84276, 0xFC13B531 - 2**32):
            fields = dict(REPORT, gametypecrc=str(mode))
            with self.assertRaises(ValueError):
                thug.process("thug", fields, DAY, self.load)
            thug.process("thug2", dict(fields, mapcrc="1435058265"), DAY, self.load)
        self.assertEqual(
            thug.persistent("thug2", self.rows, 21, 1), {"THUG2HighCombo": 400}
        )

    def test_percentile_ties_and_top_fifty(self):
        for pid, score, combo in ((1, 100, 3), (2, 200, 3), (3, 200, 5)):
            fields = dict(
                REPORT,
                pid_0=str(pid),
                id_0=str(pid),
                player_0=f"P{pid}",
                score_0=str(score),
                combo_0=str(combo),
            )
            thug.process("thug", fields, DAY, self.load)
        self.assertEqual(
            thug.render("thug", self.rows, DAY, "ratings.txt"),
            "200:151:P3\n200:51:P2\n100:1:P1\n",
        )
        for pid in range(4, 54):
            self.rows[pid, 0] = {"games": 700, "nick": f"P{pid}", "score": 100}
        output = thug.render("thug", self.rows, DAY, "ratings.txt")
        assert output is not None
        self.assertEqual(
            output.splitlines(), [f"100:500:P{pid}" for pid in range(4, 54)]
        )

    @skipUnless(
        runtime_options.get("UNISPY_TEST_POSTGRES") == "1",
        "requires disposable PostgreSQL",
    )
    def test_final_snapshot_replay_and_exclusion(self):
        db = self.enterContext(Session(get_engine()))
        name = uuid4().hex[:10]
        user = Users(email=name + "@example.test", password="fixture")
        db.add(user)
        db.flush()
        profile = Profiles(user_id=user.id, nick=name)
        db.add(profile)
        db.flush()
        proof = statsmaster.player_proof(1 ^ 0x38F371E6, user.password)
        fields = dict(REPORT, pid_0=str(profile.id), id_0="9999", auth_0=proof)
        del fields["done"]
        raw = "".join(f"\x01{k}\x01{v}" for k, v in fields.items())
        report = GameStatusSnapShot(
            game_name="thugpc",
            connection_id=1,
            session_key=name,
            game_data={"done": True, "snapshot": raw},
        )
        db.add(report)
        db.flush()
        statsmaster.process(db, report)
        statsmaster.process(db, report)
        self.assertEqual(
            statsmaster.persistent(db, "thugpc", profile.id, 0), {"Rating": 201}
        )
        self.assertEqual(
            statsmaster.render(db, "thugpc", "ratings.txt"), "1000:201:café\n"
        )
        statsmaster.rebuild(db, "thugpc", exclude=report.id)
        self.assertEqual(statsmaster.persistent(db, "thugpc", profile.id, 1), {})
        statsmaster.rebuild(db, "thugpc", restore=report.id)
        self.assertEqual(
            statsmaster.persistent(db, "thugpc", profile.id, 1),
            {"HighScore": 1000, "HighCombo": 400},
        )
