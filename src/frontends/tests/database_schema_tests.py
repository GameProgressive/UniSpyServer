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
            {
                f"{schema}.{name}"
                for schema in ("common", "gamespy")
                for name in db.get_table_names(schema=schema)
            },
            set(Base.metadata.tables),
        )
        self.assertEqual(
            set(db.get_table_names(schema="common")),
            {
                "frontend_info",
                "partner_issuers",
                "partner_rules",
                "partner_keys",
                "partner_tokens",
            },
        )
        self.assertEqual(len(db.get_table_names(schema="gamespy")), 34)
        for table in Base.metadata.sorted_tables:
            with self.subTest(table=table.fullname):
                columns = {
                    c["name"]: c
                    for c in db.get_columns(table.name, schema=table.schema)
                }
                self.assertEqual(set(columns), set(table.columns.keys()))
                for column in table.columns:
                    actual = columns[column.name]
                    self.assertEqual(actual["nullable"], column.nullable, str(column))
                    self.assertEqual(
                        str(actual["type"].compile(dialect=engine.dialect)),
                        str(column.type.compile(dialect=engine.dialect)),
                        str(column),
                    )
                    if column.computed is not None:
                        self.assertTrue(
                            actual.get("computed", {}).get("persisted"), str(column)
                        )
                    elif column.server_default is not None:
                        self.assertIsNotNone(actual["default"], str(column))
                self.assertEqual(
                    db.get_pk_constraint(table.name, schema=table.schema)[
                        "constrained_columns"
                    ],
                    table.primary_key.columns.keys(),
                )
                self.assertEqual(
                    {
                        (
                            tuple(fk["constrained_columns"]),
                            fk["referred_schema"],
                            fk["referred_table"],
                            tuple(fk["referred_columns"]),
                            fk.get("options", {}).get("ondelete"),
                        )
                        for fk in db.get_foreign_keys(
                            table.name,
                            schema=table.schema,
                            postgresql_ignore_search_path=True,
                        )
                    },
                    {
                        (
                            tuple(fk.column_keys),
                            fk.referred_table.schema,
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
                        for ix in db.get_indexes(table.name, schema=table.schema)
                        if not ix.get("duplicates_constraint")
                    },
                    {(ix.name, bool(ix.unique)) for ix in table.indexes},
                )

    def test_protocol_leases(self):
        from uuid import uuid4

        from sqlalchemy import delete

        from backends.library.database.common import FrontendInfo
        from backends.services import register
        from core.configs import ServerConfig

        server = uuid4()
        old, current, nintendo = uuid4(), uuid4(), uuid4()
        config = ServerConfig(
            server_id=server,
            server_name="Test",
            listening_address="127.0.0.1",
            listening_port=1234,
        )
        self.assertEqual(config.protocol, "gamespy")
        dwc = config.model_copy(update={"protocol": "dwc"})

        def states():
            return {
                row["protocol"]: row["online"]
                for row in register.list_services()
                if row["server_id"] == server
            }

        try:
            register.register_services(config, "127.0.0.1", old)
            register.register_services(dwc, "127.0.0.1", nintendo)
            register.register_services(config, "127.0.0.1", current)
            self.assertFalse(register.unregister(server, "Test", old))
            self.assertEqual(states(), {"gamespy": True, "dwc": True})
            self.assertTrue(register.unregister(server, "Test", nintendo, "dwc"))
            self.assertEqual(states(), {"gamespy": True, "dwc": False})
            self.assertTrue(register.unregister(server, "Test", current))
            self.assertEqual(states(), {"gamespy": False, "dwc": False})
        finally:
            register.leases.delete(
                *(register.lease_key(server, "Test", p) for p in ("gamespy", "dwc"))
            )
            with get_engine().begin() as conn:
                conn.execute(
                    delete(FrontendInfo).where(FrontendInfo.server_id == server)
                )
