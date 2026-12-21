"""PostgreSQL defaults and optional test fixtures for team17."""

DEFAULT_SQL = r"""
-- Service defaults
INSERT INTO team17.titles (title_key, display_name) VALUES
    ('worms3', 'Worms 3D'), ('wormsforts', 'Worms Forts: Under Siege');
"""

TEST_SQL = r"""
INSERT INTO team17.content_resources (title_key, host, path, body) VALUES
    ('worms3','www.team17.com','/gamespy/web/motd/1073/english',E'Welcome to UniSpy.\r\n'),
    ('wormsforts','www.team17.com','/gamespy/wormsforts/motd/70/english',E'Welcome to UniSpy.\r\n');
"""
