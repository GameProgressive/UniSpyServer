import os

from pydantic import TypeAdapter

_PREFIX = "UNISPY_BLAZE_REDIRECTOR_SERVER_INSTANCE_"


def destination() -> tuple[str, int, bool]:
    return (
        os.environ[_PREFIX + "HOST"].strip(),
        int(os.environ[_PREFIX + "PORT"]),
        TypeAdapter(bool).validate_python(os.environ[_PREFIX + "SECURE"].strip()),
    )
