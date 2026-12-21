"""Named fields on the internal JSON boundary. Repeated fields are arrays."""

from pydantic import BaseModel, Field, JsonValue


class SoapCommand(BaseModel):
    command_name: str = ""
    request_dict: dict[str, JsonValue] = Field(default_factory=dict, repr=False)
    malformed: bool = False


class AuthenticatedCommand(BaseModel):
    command_name: str = ""
    malformed: bool = False
    game_id: int | None = Field(default=None, ge=0, le=0xFFFFFFFF)
    certificate_present: bool = False
    identity: tuple[int, int] | None = None
