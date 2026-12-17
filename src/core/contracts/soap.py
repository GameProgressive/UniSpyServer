"""Named fields on the internal JSON boundary. Repeated fields are arrays."""

from pydantic import BaseModel, Field, JsonValue


class InvalidField(ValueError):
    """A SOAP field has an invalid shape or cardinality."""


class SoapCommand(BaseModel):
    command_name: str = ""
    request_dict: dict[str, JsonValue] = Field(default_factory=dict, repr=False)
    malformed: bool = False


def object_field(data: dict, name: str) -> dict:
    value = data.get(name)
    if value == "":
        return {}
    if not isinstance(value, dict):
        raise InvalidField("Expected one object")
    return value


def repeated(data: dict, name: str) -> list:
    value = data.get(name, [])
    return value if isinstance(value, list) else [value]


def scalar(data: dict, name: str, default: str | None = None) -> str:
    if not isinstance(data, dict):
        raise InvalidField("Expected object")
    value = data.get(name, default)
    if not isinstance(value, str):
        raise InvalidField("Expected one scalar")
    return value.strip()


def uint(data: dict, name: str, default: int | None = None) -> int:
    if name not in data and default is not None:
        return default
    value = scalar(data, name)
    if (
        not value.isascii()
        or not value.isdigit()
        or len(value) > 10
        or int(value) > 0xFFFFFFFF
    ):
        raise InvalidField("Expected unsigned 32-bit value")
    return int(value)


class AuthenticatedCommand(BaseModel):
    command_name: str = ""
    malformed: bool = False
    game_id: int | None = Field(default=None, ge=0, le=0xFFFFFFFF)
    certificate: dict[str, str] | None = Field(default=None, repr=False)
    proof: str | None = Field(default=None, repr=False)
