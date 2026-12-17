from pydantic import Field, JsonValue

from core.contracts.gateway import GatewayResultBase


class Direct2GameResult(GatewayResultBase):
    command_name: str = ""
    code: int = 0
    payload: dict[str, JsonValue] = Field(default_factory=dict, repr=False)
    message: str = "Success"
