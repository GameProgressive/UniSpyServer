"""Character restrictions of GameSpy buddy messages."""


def valid_message(text: str) -> bool:
    return text.isascii() and "\\" not in text and "\0" not in text
