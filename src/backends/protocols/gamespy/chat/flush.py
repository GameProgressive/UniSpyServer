"""Explicit maintenance command to clear the chat cache."""

from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine

from .data import _flush_chat_database


def main() -> None:
    with Session(get_engine()) as session, session.begin():
        _flush_chat_database(session)


if __name__ == "__main__":
    main()
