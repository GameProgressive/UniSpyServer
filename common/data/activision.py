"""PostgreSQL defaults and optional test fixtures for activision."""

DEFAULT_SQL = r"""
-- Service defaults
INSERT INTO activision.th_publication_settings DEFAULT VALUES;
INSERT INTO activision.th_vaults (root, filetype) VALUES
    ('levels','cap'), ('skaters','cas'), ('goals','cag'), ('tricks','cat');

INSERT INTO activision.th_assets (host, path, body) VALUES
    ('www.thugonline.com','/levels/dir_list.txt',E'Community\r\n'),
    ('www.thugonline.com','/skaters/dir_list.txt',E'Community\r\n'),
    ('www.thugonline.com','/goals/dir_list.txt',E'Community\r\n'),
    ('www.thugonline.com','/tricks/dir_list.txt',E'Community\r\n');
"""

TEST_SQL = r"""
-- Both formats contain the synthetic message 'Welcome to UniSpy.' only.
INSERT INTO activision.th_assets (host, path, body) VALUES
    ('www.thugonline.com','/motd.txt','2039516426 0 Welcome to UniSpy.'),
    ('www.thug2online.com','/motd.dat',decode('ddd4d715796d6d6d3a08010e0200084d19024d3803043e1d14436d6d','hex')),
    ('www.thug2online.com','/testmotd.dat',decode('ddd4d715796d6d6d3a08010e0200084d19024d3803043e1d14436d6d','hex'));
"""
