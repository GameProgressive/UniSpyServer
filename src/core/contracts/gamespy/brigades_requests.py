from typing import Annotated, Literal

from pydantic import BaseModel, Field

from core.contracts import gateway
from core.contracts.soap import AuthenticatedCommand, SoapDebug

Identifier = Annotated[int, Field(ge=0, le=0xFFFFFFFF, strict=True)]


class Brigade(BaseModel):
    game_id: Identifier | None = None
    brigade_id: Identifier | None = None
    creator_profile_id: Identifier | None = None
    leader_profile_id: Identifier | None = None
    recruiting_type: Identifier | None = None
    name: str | None = None
    tag: str | None = None
    url: str | None = None
    motd: str | None = None


class Role(BaseModel):
    brigade_id: Identifier | None = None
    role_id: Identifier | None = None
    role_name: str | None = None
    is_default: bool | None = None


class BrigadeFields(BaseModel):
    file_id: Identifier | None = None
    brigade_id: Identifier | None = None
    brigade_history_entry_type: Identifier | None = None
    brigade_member_id: Identifier | None = None
    brigade_recruiting_type: Identifier | None = None
    entitlement_id: Identifier | None = None
    match_id: Identifier | None = None
    max_results: Identifier | None = None
    on_brigade: Identifier | None = None
    role_id: Identifier | None = None
    statuses: Identifier | None = None
    target_profile_id: Identifier | None = None
    to_profile_id: Identifier | None = None
    action: str | None = None
    custom_title: str | None = None
    date_created: float | None = None
    message: str | None = None
    search_pattern: str | None = None

    brigade: Brigade | None = None
    role: Role | None = None
    entitlement_ids: list[Identifier] = Field(default_factory=list)
    extra_params: list[str] = Field(default_factory=list)


class BrigadesCommand(AuthenticatedCommand):
    fields: BrigadeFields = Field(default_factory=BrigadeFields)


class BrigadesRequest(gateway.FlatRequest, BrigadesCommand):
    debug_request: SoapDebug | None = Field(default=None, repr=False)
    session_token: str = Field(default="", repr=False)
    listener: Literal["Brigades"] = "Brigades"
