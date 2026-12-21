"""Disposable team17 test fixtures."""

from psycopg import Cursor


def load(cursor: Cursor) -> None:
    cursor.execute(
        r"""
        INSERT INTO team17.content_resources (title_key, host, path, body) VALUES
            ('worms3','www.team17.com','/gamespy/web/motd/1073/english',E'Welcome to UniSpy.\r\n'),
            ('wormsforts','www.team17.com','/gamespy/wormsforts/motd/70/english',E'Welcome to UniSpy.\r\n');
        """
    )
