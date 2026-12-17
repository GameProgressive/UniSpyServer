from core.settings import runtime_options

from pydantic import TypeAdapter

_PREFIX = "UNISPY_BLAZE_REDIRECTOR_SERVER_INSTANCE_"


def destination() -> tuple[str, int, bool]:
    return (
        runtime_options[_PREFIX + "HOST"].strip(),
        int(runtime_options[_PREFIX + "PORT"]),
        TypeAdapter(bool).validate_python(runtime_options[_PREFIX + "SECURE"].strip()),
    )
