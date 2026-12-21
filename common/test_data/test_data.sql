-- Load once after common/init.sql in a disposable test database.
\set ON_ERROR_STOP on
BEGIN;

INSERT INTO gamespy.games (game_id, game_name, secret_key, description, disabled)
VALUES (1, 'gmtest', 'HA6zkS', 'SDK', false);

-- Both formats contain the synthetic message 'Welcome to UniSpy.' only.
INSERT INTO activision.th_assets (host, path, body) VALUES
    ('www.thugonline.com','/motd.txt','2039516426 0 Welcome to UniSpy.'),
    ('www.thug2online.com','/motd.dat',decode('ddd4d715796d6d6d3a08010e0200084d19024d3803043e1d14436d6d','hex')),
    ('www.thug2online.com','/testmotd.dat',decode('ddd4d715796d6d6d3a08010e0200084d19024d3803043e1d14436d6d','hex'));

INSERT INTO team17.content_resources (title_key, host, path, body) VALUES
    ('worms3','www.team17.com','/gamespy/web/motd/1073/english',E'Welcome to UniSpy.\r\n'),
    ('wormsforts','www.team17.com','/gamespy/wormsforts/motd/70/english',E'Welcome to UniSpy.\r\n');

COMMIT;
