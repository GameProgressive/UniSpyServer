from pydantic import Field, JsonValue

from core.contracts.gateway import GatewayResultBase


class BrigadesResult(GatewayResultBase):
    command_name: str = ""
    code: int = 0
    message: str = "Success"
    status_code: int = 0
    rows: list[dict[str, JsonValue]] = Field(default_factory=list, repr=False)
