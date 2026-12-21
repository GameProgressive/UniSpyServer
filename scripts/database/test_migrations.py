"""Run on isolated loopback CI only. Each test owns a new random database."""

import os
import re
import shutil
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from typing import LiteralString, cast
from uuid import uuid4

import psycopg
import sqlalchemy as sa
from psycopg import sql
from sqlalchemy.orm import Session, registry

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from backends.library.database.chat import ChatChannelCaches as Channel
from backends.library.database.chat import ChatChannelUserCaches as Member
from backends.library.database.chat import ChatUserCaches as ChatUser
from backends.library.database.gamespy import Users
from backends.library.database.migrate import DDL, run
from backends.library.database.migration_files import ROOT, MigrationError, migrations
from backends.library.database.migration_models import SchemaMigration as History


@unittest.skipUnless(
    os.getenv("PGHOST") == "127.0.0.1" and os.getenv("PGDATABASE") == "unispy_ci",
    "requires disposable CI PostgreSQL",
)
class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.name = "migration_test_" + uuid4().hex
        admin = self.enterContext(psycopg.connect(autocommit=True))
        ident = sql.Identifier(self.name)
        admin.execute(sql.SQL("CREATE DATABASE {}").format(ident))
        self.addCleanup(admin.execute, sql.SQL("DROP DATABASE {}").format(ident))
        self.db = self.enterContext(psycopg.connect(dbname=self.name, autocommit=True))
        self.root = Path(self.enterContext(TemporaryDirectory()))
        shutil.copytree(ROOT / "migrations", self.root / "migrations")
        self.versions = self.root / "migrations/versions"
        self.files = migrations(self.root)

        engine = sa.create_engine(
            "postgresql+psycopg://", connect_args={"dbname": self.name}
        )
        self.addCleanup(engine.dispose)
        self.session = self.enterContext(Session(engine))

    def apply_fixture(self, script: str):
        # These fixtures are the repository's versioned migration files.
        self.db.execute(cast(LiteralString, script))

    def legacy_model(self, schema, table):
        # Reflect each historical layout before the migration renames its columns.
        mapping = registry()
        relation = sa.Table(
            table,
            mapping.metadata,
            schema=schema,
            autoload_with=self.session.connection(),
        )
        model = type(table, (), {})
        mapping.map_imperatively(
            model,
            relation,
            primary_key=list(relation.primary_key) or list(relation.columns),
        )
        return model

    def scalar(self, statement):
        with self.session.begin():
            return self.session.scalar(statement)

    def seed_user(self, email):
        with self.session.begin():
            user = self.legacy_model("unispy", "users")
            self.session.execute(sa.insert(user).values(email=email, password="test"))

    def test_empty_dry_run_and_repeat(self):
        self.assertEqual(len(run(self.db, dry_run=True)), len(self.files))
        self.assertIsNone(self.scalar(sa.select(sa.func.to_regnamespace("common"))))
        run(self.db)
        self.assertEqual(self.scalar(sa.select(sa.func.count()).select_from(Users)), 0)
        self.assertEqual(run(self.db), run(self.db, check=True))
        self.assertEqual(
            self.scalar(sa.select(sa.func.count()).select_from(History)),
            len(self.files),
        )

    def test_legacy_keeps_account_and_adopts_existing_groups(self):
        self.apply_fixture(self.files[0].sql)
        self.seed_user("old@example.test")
        self.apply_fixture(self.files[1].sql)
        self.apply_fixture(self.files[6].sql)
        run(self.db)
        self.assertEqual(self.scalar(sa.select(Users.email)), "old@example.test")
        self.assertEqual(
            self.scalar(
                sa.select(
                    sa.func.array_agg(History.version).aggregate_order_by(
                        History.version
                    )
                ).where(History.baseline)
            ),
            [1, 2, 7],
        )
        self.db.execute("DROP TABLE common.schema_migrations")
        run(self.db)
        self.assertTrue(
            self.scalar(
                sa.select(sa.func.bool_and(History.baseline)).where(
                    History.version <= 9
                )
            )
        )

    def test_upgrade_recorded_chat_version(self):
        for file in self.files[:9]:
            self.apply_fixture(file.sql)
        self.db.execute(DDL)
        for file in self.files[:9]:
            with self.session.begin():
                self.session.add(
                    History(
                        version=file.version,
                        name=file.name,
                        checksum=file.checksum,
                        execution_ms=0,
                        baseline=False,
                    )
                )
        self.assertEqual(run(self.db, dry_run=True)[0], "Apply 0010 chat_normalization")
        self.assertEqual(self.scalar(sa.select(sa.func.max(History.version))), 9)
        run(self.db)
        self.assertFalse(
            self.scalar(sa.select(History.baseline).where(History.version == 10))
        )
        run(self.db, check=True)

    def test_frontend_digests_preserve_existing_keys_and_files(self):
        for file in self.files[:10]:
            self.apply_fixture(file.sql)
        with self.session.begin():
            keys = self.legacy_model("gamespy", "gcd_keys")
            services = self.legacy_model("gamespy", "arcade_services")
            assets = self.legacy_model("gamespy", "arcade_service_files")
            self.session.execute(sa.insert(keys).values(product_id=1, cd_key="fixture"))
            self.session.execute(sa.insert(services).values(key="demo"))
            self.session.execute(
                sa.insert(assets).values(
                    service_key="demo", name="old", body=b"fixture"
                )
            )
        original = self.scalar(sa.select(keys.key_hash))
        self.assertTrue(original)
        self.assertEqual(original, self.scalar(sa.select(assets.md5)))
        run(self.db)
        run(self.db, check=True)
        self.assertEqual(original, self.scalar(sa.select(keys.key_hash)))
        self.assertEqual(original, self.scalar(sa.select(assets.md5)))
        with self.session.begin():
            self.session.execute(
                sa.insert(keys).values(product_id=2, key_hash=original)
            )
            self.session.execute(
                sa.insert(assets).values(
                    service_key="demo", name="new", body=b"fixture", md5=original
                )
            )
        self.assertEqual(2, self.scalar(sa.select(sa.func.count()).select_from(keys)))

    def test_normalize_shared_chat(self):
        for file in self.files[:9]:
            self.apply_fixture(file.sql)
        with self.session.begin():
            old_channel = self.legacy_model("common", "chat_channel_caches")
            old_user = self.legacy_model("common", "chat_user_caches")
            old_member = self.legacy_model("common", "chat_channel_user_caches")
            peer = {
                "nick_name": "host",
                "server_id": uuid4(),
                "remote_ip": "127.0.0.1",
                "remote_port": 3000,
            }
            self.session.execute(
                sa.insert(old_channel).values(
                    channel_name="#old",
                    server_id=uuid4(),
                    game_name="test",
                    room_name="old",
                    group_id=1,
                    max_num_user=8,
                    modes=["n", "t", "i"],
                    banned_nicks=["mask"],
                    invited_nicks=["guest"],
                    password="secret",
                )
            )
            self.session.execute(sa.insert(old_user).values(**peer))
            self.session.execute(
                sa.insert(old_member).values(
                    **peer,
                    user_name="host",
                    channel_name="#old",
                    is_voiceable=True,
                    is_channel_creator=True,
                    is_channel_operator=True,
                )
            )
        run(self.db)
        with self.session.begin():
            row = self.session.execute(
                sa.select(
                    Channel.channel_modes,
                    Channel.ban_rules,
                    Channel.invitations,
                    Channel.password,
                    Channel.max_num_user,
                )
            ).one()
        self.assertEqual(
            row,
            (
                ["no_external_messages", "operator_only_topic", "invite_only"],
                ["mask"],
                ["guest"],
                "secret",
                8,
            ),
        )
        with self.session.begin():
            self.assertEqual(
                self.session.execute(
                    sa.select(Member.display_name, Member.role, Member.member_modes)
                ).one(),
                ("host", "owner", ["voice"]),
            )
            directory = self.legacy_model("common", "chat_members")
            self.assertEqual(
                self.session.scalar(
                    sa.select(directory.member_id).where(
                        directory.protocol == "peerchat"
                    )
                ),
                "host",
            )
        run(self.db, check=True)
        with self.session.begin():
            self.session.execute(
                sa.delete(ChatUser).where(ChatUser.display_name == "host")
            )
        self.assertEqual(self.scalar(sa.select(sa.func.count()).select_from(Member)), 0)

    def test_p1_and_legacy_column_upgrade(self):
        self.apply_fixture(self.files[0].sql)
        self.db.execute("ALTER TABLE unispy.grouplist DROP CONSTRAINT grouplist_pkey")
        legacy = (self.root / "migrations/schema_p1.sql").read_text()
        for table, old, new in re.findall(
            r"ALTER TABLE (\w+) RENAME COLUMN (\w+) TO (\w+);", legacy
        ):
            self.db.execute(
                sql.SQL("ALTER TABLE unispy.{} RENAME COLUMN {} TO {}").format(
                    sql.Identifier(table), sql.Identifier(new), sql.Identifier(old)
                )
            )
        self.seed_user("legacy@example.test")
        self.assertIn("Repair schema_p1", run(self.db))
        self.assertEqual(self.scalar(sa.select(Users.email)), "legacy@example.test")

    def test_partial_schema_is_not_stamped(self):
        self.apply_fixture(self.files[0].sql)
        self.db.execute("ALTER TABLE unispy.users DROP COLUMN email")
        with self.assertRaisesRegex(MigrationError, "unispy.users"):
            run(self.db)
        self.assertIsNone(self.scalar(sa.select(sa.func.to_regnamespace("common"))))

    def test_nested_checksum_downgrade_and_gaps(self):
        run(self.db)
        child = self.root / "migrations/sce/world.sql"
        original = child.read_bytes()
        child.write_bytes(original + b"\n-- edited\n")
        with self.assertRaisesRegex(MigrationError, "checksum"):
            run(self.db, self.root)
        child.write_bytes(original)
        (self.versions / f"{len(self.files) + 2:04}_gap.sql").write_text("SELECT 1;")
        with self.assertRaisesRegex(MigrationError, "duplicate"):
            run(self.db, self.root)
        with self.session.begin():
            latest = sa.select(sa.func.max(History.version)).scalar_subquery()
            self.session.execute(
                sa.update(History).where(History.version == latest).values(version=9999)
            )
        with self.assertRaisesRegex(MigrationError, "newer"):
            run(self.db)

    def test_incremental_failure_rolls_back_and_retry_works(self):
        run(self.db)
        path = self.versions / f"{len(self.files) + 1:04}_sample.sql"
        create = "CREATE TABLE common.sample(id integer);"
        path.write_text(create + "SELECT 1/0;")
        with self.assertRaises(psycopg.errors.DivisionByZero):
            run(self.db, self.root)
        self.assertIsNone(self.scalar(sa.select(sa.func.to_regclass("common.sample"))))
        self.assertEqual(
            self.scalar(sa.select(sa.func.max(History.version))),
            len(self.files),
        )
        path.write_text(create)
        self.assertEqual(
            run(self.db, self.root), [f"Apply {len(self.files) + 1:04} sample"]
        )
        self.assertEqual(
            self.scalar(sa.select(sa.func.max(History.version))),
            len(self.files) + 1,
        )

    def test_versioned_schema_drift(self):
        run(self.db)
        self.db.execute("ALTER TABLE gamespy.users ALTER COLUMN email DROP NOT NULL")
        with self.assertRaisesRegex(MigrationError, "gamespy.users"):
            run(self.db, check=True)

    def test_failed_script_cannot_commit_early(self):
        run(self.db)
        path = self.versions / f"{len(self.files) + 1:04}_unsafe.sql"
        path.write_text(
            "CREATE TABLE common.early(id integer); /* unexpected */ COMMIT;"
        )
        with self.assertRaises((psycopg.Error, MigrationError)):
            run(self.db, self.root)
        self.assertIsNone(self.scalar(sa.select(sa.func.to_regclass("common.early"))))

    def test_partial_history(self):
        run(self.db)
        with self.session.begin():
            self.session.execute(sa.delete(History).where(History.version == 2))
        with self.assertRaisesRegex(MigrationError, "Missing database migration 2"):
            run(self.db)

    def test_parallel_upgraders(self):
        barrier = Barrier(2)

        def worker():
            with psycopg.connect(dbname=self.name) as db:
                barrier.wait(timeout=10)
                return len(run(db))

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: worker(), range(2)))
        self.assertEqual(sorted(results), [1, len(self.files)])


if __name__ == "__main__":
    unittest.main()
