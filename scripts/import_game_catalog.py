"""Import only the game catalog from a trusted pre-P1 UniSpy_pg.sql dump.

Run after initializing an empty P1 database. Use libpq environment variables
to select the destination. Never execute SQL from the input file.
"""

import io
import sys

import psycopg

TABLES = {
    "COPY unispy.games (gameid, gamename, secretkey, description, disabled) FROM stdin;": "COPY gamespy.games (game_id, game_name, secret_key, description, disabled) FROM STDIN",
    "COPY unispy.grouplist (groupid, gameid, roomname) FROM stdin;": "COPY gamespy.grouplist (group_id, game_id, room_name) FROM STDIN",
    "COPY unispy.partner (partnerid, partnername) FROM stdin;": "COPY gamespy.partner (partner_id, partner_name) FROM STDIN",
}


def main():
    pending = dict(TABLES)
    with psycopg.connect("") as connection, connection.cursor() as cursor:
        for line in sys.stdin:
            statement = pending.pop(line.rstrip("\n"), None)
            if statement is None:
                continue
            data = io.StringIO()
            for row in sys.stdin:
                if row.rstrip("\n") == r"\.":
                    break
                data.write(row)
            else:
                raise ValueError("Incomplete catalog COPY block")
            with cursor.copy(statement) as copy:
                copy.write(data.getvalue())
        if pending:
            raise ValueError("Expected games, grouplist and partner from a P0 dump")
        cursor.execute("""
            SELECT setval(pg_get_serial_sequence('gamespy.partner', 'partner_id'),
                          COALESCE(max(partner_id), 1), max(partner_id) IS NOT NULL)
            FROM gamespy.partner
        """)


if __name__ == "__main__":
    main()
