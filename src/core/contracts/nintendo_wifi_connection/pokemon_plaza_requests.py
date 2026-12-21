from . import http as http
from . import pokemon as pokemon


from pydantic import BaseModel, ConfigDict


class RuntimeState(BaseModel):
    model_config = ConfigDict(
        extra="forbid", ser_json_bytes="base64", val_json_bytes="base64"
    )
    schedule: bytes | None = None
    vip: bytes | None = None
    questionnaire: bytes | None = None


class PokemonPlazaRequest(http.FlatRequest, pokemon.Query):
    state: RuntimeState | None = None
