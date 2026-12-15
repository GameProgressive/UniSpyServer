"""Check the SQL bootstrap against the backend's mapped PostgreSQL schema."""

import os
import unittest

from sqlalchemy import inspect

from backends.library.database.pg_orm import Base, get_engine


@unittest.skipUnless(
    os.getenv("UNISPY_TEST_POSTGRES") == "1", "requires disposable PostgreSQL"
)
class SchemaTests(unittest.TestCase):
    def test_schema(self):
        engine = get_engine()
        db = inspect(engine)
        self.assertEqual(
            set(db.get_table_names(schema="unispy")), set(Base.metadata.tables)
        )
        for table in Base.metadata.sorted_tables:
            with self.subTest(table=table.name):
                columns = {c["name"]: c for c in db.get_columns(table.name)}
                self.assertEqual(set(columns), set(table.columns.keys()))
                for column in table.columns:
                    actual = columns[column.name]
                    self.assertEqual(actual["nullable"], column.nullable, str(column))
                    self.assertEqual(
                        str(actual["type"].compile(dialect=engine.dialect)),
                        str(column.type.compile(dialect=engine.dialect)),
                        str(column),
                    )
                    if column.server_default is not None:
                        self.assertIsNotNone(actual["default"], str(column))
                self.assertEqual(
                    db.get_pk_constraint(table.name)["constrained_columns"],
                    table.primary_key.columns.keys(),
                )
                self.assertEqual(
                    {
                        (
                            tuple(fk["constrained_columns"]),
                            fk["referred_table"],
                            tuple(fk["referred_columns"]),
                            fk.get("options", {}).get("ondelete"),
                        )
                        for fk in db.get_foreign_keys(table.name)
                    },
                    {
                        (
                            tuple(fk.column_keys),
                            fk.referred_table.name,
                            tuple(e.column.name for e in fk.elements),
                            fk.ondelete,
                        )
                        for fk in table.foreign_key_constraints
                    },
                )
                self.assertEqual(
                    {
                        (ix["name"], bool(ix["unique"]))
                        for ix in db.get_indexes(table.name)
                        if not ix.get("duplicates_constraint")
                    },
                    {(ix.name, bool(ix.unique)) for ix in table.indexes},
                )
