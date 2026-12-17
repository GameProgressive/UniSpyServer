"""Check the SQL bootstrap against the backend's mapped PostgreSQL schema."""

import unittest

from sqlalchemy import inspect

from backends.library.database.pg_orm import Base, get_engine
from core.settings import runtime_options

# SQL-only protocol stores are intentionally outside the legacy ORM metadata.
PROTOCOL_TABLES = {
    "common.schema_migrations",
    "common.broker_events",
    "gamespy.login_tickets",
    "gamespy.peerchat_relay_allocations",
    "common.partner_request_nonces",
    "activision.th_assets",
    "activision.th_publication_settings",
    "activision.th_reviewers",
    "activision.th_upload_rate",
    "activision.th_uploads",
    "activision.th_vaults",
    "bioware.biomaster_accounts",
    "bioware.biomaster_availability",
    "bioware.biomaster_buddies",
    "bioware.biomaster_cdkeys",
    "bioware.biomaster_presence",
    "bioware.biomaster_servers",
    "ea.cnc_content",
    "ea.cnc_ladder_reports",
    "ea.crysis2_telemetry_files",
    "ea.crysis2_telemetry_uploads",
    "ea.crysis2_webdata",
    "ea.fesl_accounts",
    "ea.fesl_entitlements",
    "ea.fesl_game_features",
    "ea.fesl_grants",
    "ea.fesl_personas",
    "ea.fesl_sessions",
    "ea.fesl_title_data",
    "ea.theater_games",
    "ea.theater_players",
    "gamespy.account_web_limits",
    "gamespy.account_web_pages",
    "gamespy.account_web_queue",
    "gamespy.account_web_reminders",
    "gamespy.arcade_arena_endpoints",
    "gamespy.arcade_arena_ladders",
    "gamespy.arcade_arena_members",
    "gamespy.arcade_arena_teams",
    "common.arcade_chatclubs",
    "gamespy.arcade_crash_reports",
    "gamespy.arcade_documents",
    "gamespy.arcade_file_publications",
    "gamespy.arcade_profile_images",
    "gamespy.arcade_service_files",
    "gamespy.arcade_services",
    "gamespy.arcade_user_files",
    "gamespy.bfmc_clan_members",
    "gamespy.bfmc_clans",
    "gamespy.bfmc_player_stats",
    "gamespy.brigades_groups",
    "gamespy.brigades_history",
    "gamespy.brigades_members",
    "gamespy.brigades_messages",
    "gamespy.brigades_roles",
    "gamespy.direct2game_accounts",
    "gamespy.direct2game_downloads",
    "gamespy.direct2game_entitlements",
    "gamespy.direct2game_items",
    "gamespy.direct2game_orders",
    "gamespy.direct2game_stores",
    "gamespy.pt_current_versions",
    "gamespy.pt_distributions",
    "gamespy.pt_file_mirrors",
    "gamespy.pt_files",
    "gamespy.pt_patch_routes",
    "gamespy.pt_products",
    "gamespy.pt_subscriptions",
    "gamespy.pt_usage_events",
    "gamespy.pt_usage_hourly",
    "gamespy.pt_usage_state",
    "gamespy.pt_versions",
    "public_api.catalog",
    "public_api.profile_claims",
    "sce.dme_clients",
    "sce.dnas_error_response",
    "sce.dnas_responses",
    "sce.dnas_sessions",
    "sce.dnas_titles",
    "sce.mas_accounts",
    "sce.mas_sessions",
    "sce.medius_connections",
    "common.mls_channel_players",
    "common.mls_channels",
    "sce.mls_clans",
    "sce.mls_connections",
    "sce.mls_game_world_players",
    "sce.mls_game_worlds",
    "sce.muis_announcements",
    "sce.muis_clan_members",
    "sce.muis_clans",
    "sce.muis_player_stats",
    "sce.muis_universes",
    "sce.np_accounts",
    "sce.np_relationships",
    "sce.np_sessions",
    "sce.np_worlds",
    "sce.svo_accounts",
    "sce.svo_sessions",
    "team17.content_resources",
    "team17.titles",
}


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "requires disposable PostgreSQL"
)
class SchemaTests(unittest.TestCase):
    def test_chat_views_do_not_expose_credentials(self):
        db = inspect(get_engine())
        for view, fields in {
            "chat_channels": {"title", "capacity"},
            "chat_members": {"member_id"},
        }.items():
            self.assertEqual(
                {c["name"] for c in db.get_columns(view, schema="common")},
                {"protocol", "application", "channel_id"} | fields,
            )

    def test_schema(self):
        engine = get_engine()
        db = inspect(engine)
        self.assertEqual(
            {
                f"{schema}.{name}"
                for schema in (
                    "common",
                    "gamespy",
                    "ea",
                    "sce",
                    "public_api",
                    "bioware",
                    "team17",
                    "activision",
                )
                for name in db.get_table_names(schema=schema)
            },
            set(Base.metadata.tables) | PROTOCOL_TABLES,
        )
        self.assertEqual(
            set(db.get_table_names(schema="common")),
            {
                "frontend_info",
                "relay_leases",
                "partner_request_nonces",
                "schema_migrations",
                "broker_events",
                "chat_channel_caches",
                "chat_user_caches",
                "chat_channel_user_caches",
                "mls_channels",
                "mls_channel_players",
                "arcade_chatclubs",
                "partner_issuers",
                "partner_rules",
                "partner_keys",
                "partner_tokens",
            },
        )
        self.assertEqual(
            sum(t.schema == "gamespy" for t in Base.metadata.tables.values()), 31
        )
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

        from sqlalchemy.orm import Session

        session = self.enterContext(Session(get_engine()))

        def states():
            return {
                row["protocol"]: row["online"]
                for row in register.list_services(db=session)
                if row["server_id"] == server
            }

        register.register_services(config, "127.0.0.1", old, db=session)
        with self.assertRaises(register.LeaseConflict):
            register.register_services(dwc, "127.0.0.1", nintendo, db=session)
        with self.assertRaises(register.LeaseConflict):
            register.register_services(config, "127.0.0.1", current, db=session)
        self.assertTrue(register.unregister(server, "Test", old, db=session))
        register.register_services(dwc, "127.0.0.1", nintendo, db=session)
        self.assertFalse(register.unregister(server, "Test", old, db=session))
        self.assertEqual(states(), {"gamespy": False, "dwc": True})
        self.assertTrue(
            register.unregister(server, "Test", nintendo, "dwc", db=session)
        )
        register.register_services(config, "127.0.0.1", current, db=session)
        self.assertEqual(states(), {"gamespy": True, "dwc": False})
        self.assertTrue(register.unregister(server, "Test", current, db=session))
        self.assertEqual(states(), {"gamespy": False, "dwc": False})
