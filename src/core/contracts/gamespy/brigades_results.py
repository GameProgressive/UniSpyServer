from pydantic import Field, JsonValue

from core.contracts.gateway import GatewayResultBase


class BrigadesResult(GatewayResultBase):
    command_name: str = ""
    outcome: str = "ok"
    rows: list[dict[str, JsonValue]] = Field(default_factory=list, repr=False)
