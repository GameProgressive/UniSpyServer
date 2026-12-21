"""Disposable activision test fixtures."""

from psycopg import Cursor


def load(cursor: Cursor) -> None:
    cursor.execute(
        r"""
        -- Both formats contain the synthetic message 'Welcome to UniSpy.' only.
        INSERT INTO activision.th_assets (host, path, body) VALUES
            ('www.thugonline.com','/motd.txt','2039516426 0 Welcome to UniSpy.'),
            ('www.thug2online.com','/motd.dat',decode('ddd4d715796d6d6d3a08010e0200084d19024d3803043e1d14436d6d','hex')),
            ('www.thug2online.com','/testmotd.dat',decode('ddd4d715796d6d6d3a08010e0200084d19024d3803043e1d14436d6d','hex'));
        """
    )
