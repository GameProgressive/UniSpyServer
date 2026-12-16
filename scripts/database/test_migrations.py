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
from uuid import uuid4

import psycopg
from psycopg import sql

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from backends.library.database.migrate import run
from backends.library.database.migration_files import ROOT, MigrationError, migrations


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

    def scalar(self, statement):
        return self.db.execute(statement).fetchone()[0]

    def test_empty_dry_run_and_repeat(self):
        self.assertEqual(len(run(self.db, dry_run=True)), len(self.files))
        self.assertIsNone(self.scalar("SELECT to_regnamespace('common')"))
        run(self.db)
        self.assertEqual(self.scalar("SELECT count(*) FROM gamespy.users"), 0)
        self.assertEqual(run(self.db), run(self.db, check=True))
        self.assertEqual(
            self.scalar("SELECT count(*) FROM common.schema_migrations"),
            len(self.files),
        )

    def test_legacy_keeps_account_and_adopts_existing_groups(self):
        self.db.execute(self.files[0].sql)
        self.db.execute(
            "INSERT INTO unispy.users(email,password) VALUES ('old@example.test','test')"
        )
        self.db.execute(self.files[1].sql)
        self.db.execute(self.files[6].sql)
        run(self.db)
        self.assertEqual(
            self.scalar("SELECT email FROM gamespy.users"), "old@example.test"
        )
        self.assertEqual(
            self.scalar(
                "SELECT array_agg(version ORDER BY version) FROM common.schema_migrations WHERE baseline"
            ),
            [1, 2, 7],
        )
        self.db.execute("DROP TABLE common.schema_migrations")
        run(self.db)
        self.assertTrue(
            self.scalar(
                "SELECT bool_and(baseline) FROM common.schema_migrations WHERE version<=9"
            )
        )

    def test_p1_and_legacy_column_upgrade(self):
        self.db.execute(self.files[0].sql)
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
        self.db.execute(
            "INSERT INTO unispy.users(email,password) VALUES ('legacy@example.test','test')"
        )
        self.assertIn("Repair schema_p1", run(self.db))
        self.assertEqual(
            self.scalar("SELECT email FROM gamespy.users"), "legacy@example.test"
        )

    def test_partial_schema_is_not_stamped(self):
        self.db.execute(self.files[0].sql)
        self.db.execute("ALTER TABLE unispy.users DROP COLUMN email")
        with self.assertRaisesRegex(MigrationError, "unispy.users"):
            run(self.db)
        self.assertIsNone(self.scalar("SELECT to_regnamespace('common')"))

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
        self.db.execute(
            "UPDATE common.schema_migrations SET version=9999 WHERE version=(SELECT max(version) FROM common.schema_migrations)"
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
        self.assertIsNone(self.scalar("SELECT to_regclass('common.sample')"))
        self.assertEqual(
            self.scalar("SELECT max(version) FROM common.schema_migrations"),
            len(self.files),
        )
        path.write_text(create)
        self.assertEqual(
            run(self.db, self.root), [f"Apply {len(self.files) + 1:04} sample"]
        )
        self.assertEqual(
            self.scalar("SELECT max(version) FROM common.schema_migrations"),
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
        self.assertIsNone(self.scalar("SELECT to_regclass('common.early')"))

    def test_partial_history(self):
        run(self.db)
        self.db.execute("DELETE FROM common.schema_migrations WHERE version=2")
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
