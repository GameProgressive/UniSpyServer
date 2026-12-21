"""Load test fixtures into an initialized disposable PostgreSQL database."""

import argparse

import psycopg

import activision
import gamespy
import team17


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test-data", action="store_true", required=True)
    parser.parse_args()
    with psycopg.connect() as connection, connection.cursor() as cursor:
        gamespy.load(cursor)
        activision.load(cursor)
        team17.load(cursor)


if __name__ == "__main__":
    main()
