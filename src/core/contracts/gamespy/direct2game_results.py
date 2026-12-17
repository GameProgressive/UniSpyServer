from pydantic import Field, JsonValue

from core.contracts.gateway import Response


class Direct2GameResult(Response):
    command_name: str = ""
    code: int = 0
    payload: dict[str, JsonValue] = Field(default_factory=dict, repr=False)
    message: str = "Success"
