from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from core.contracts import gateway
from core.contracts.soap import AuthenticatedCommand

Identifier = Annotated[int, Field(ge=0, le=0xFFFFFFFF, strict=True)]


class Brigade(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    game_id: Identifier | None = Field(default=None, alias="GameID")
    brigade_id: Identifier | None = Field(default=None, alias="BrigadeID")
    creator_profile_id: Identifier | None = Field(
        default=None, alias="CreatorProfileID"
    )
    leader_profile_id: Identifier | None = Field(default=None, alias="LeaderProfileID")
    recruiting_type: Identifier | None = Field(default=None, alias="RecruitingType")
    name: str | None = Field(default=None, alias="Name")
    tag: str | None = Field(default=None, alias="Tag")
    url: str | None = Field(default=None, alias="Url")
    motd: str | None = Field(default=None, alias="MotD")


class Role(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    brigade_id: Identifier | None = Field(default=None, alias="BrigadeID")
    role_id: Identifier | None = Field(default=None, alias="RoleID")
    role_name: str | None = Field(default=None, alias="RoleName")
    is_default: str | None = Field(default=None, alias="IsDefault")


class BrigadeFields(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    file_id: Identifier | None = Field(default=None, alias="FileID")
    brigade_id: Identifier | None = Field(default=None, alias="BrigadeID")
    brigade_history_entry_type: Identifier | None = Field(
        default=None, alias="BrigadeHistoryEntryType"
    )
    brigade_member_id: Identifier | None = Field(default=None, alias="BrigadeMemberID")
    brigade_recruiting_type: Identifier | None = Field(
        default=None, alias="BrigadeRecruitingType"
    )
    entitlement_id: Identifier | None = Field(default=None, alias="EntitlementID")
    match_id: Identifier | None = Field(default=None, alias="MatchID")
    max_results: Identifier | None = Field(default=None, alias="MaxResults")
    on_brigade: Identifier | None = Field(default=None, alias="OnBrigade")
    role_id: Identifier | None = Field(default=None, alias="RoleID")
    statuses: Identifier | None = Field(default=None, alias="Statuses")
    target_profile_id: Identifier | None = Field(default=None, alias="TargetProfileID")
    to_profile_id: Identifier | None = Field(default=None, alias="ToProfileID")
    action: str | None = Field(default=None, alias="Action")
    custom_title: str | None = Field(default=None, alias="CustomTitle")
    date_created: float | None = Field(default=None, alias="DateCreated")
    message: str | None = Field(default=None, alias="Message")
    search_pattern: str | None = Field(default=None, alias="SearchPattern")

    brigade: Brigade | None = Field(default=None, alias="Brigade")
    role: Role | None = Field(default=None, alias="Role")
    entitlement_ids: list[Identifier] = Field(
        default_factory=list, alias="EntitlementIDs"
    )
    extra_params: list[str] = Field(default_factory=list, alias="ExtraParams")


class BrigadesCommand(AuthenticatedCommand):
    fields: BrigadeFields = Field(default_factory=BrigadeFields)


class BrigadesRequest(gateway.FlatRequest, BrigadesCommand):
    listener: Literal["Brigades"] = "Brigades"
