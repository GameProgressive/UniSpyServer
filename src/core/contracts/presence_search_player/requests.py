from .base import (
    RequestBase,
)
from .enums import (
    SearchType,
)


class CheckRequest(RequestBase):
    login_ticket: str = ""
    nick: str
    password: str
    email: str
    partner_id: int


class NewUserRequest(RequestBase):
    grant_envelope: str = ""
    nick: str
    email: str
    password: str
    uniquenick: str | None
    product_id: int
    game_name: str
    partner_id: int
    cd_key: str | None
    game_port: int | None


class NicksRequest(RequestBase):
    password: str
    email: str
    is_require_uniquenicks: bool


class OthersListRequest(RequestBase):
    profile_ids: list[int]


class OthersRequest(RequestBase):
    profile_id: int
    game_name: str


class SearchRequest(RequestBase):
    subprofile_id: str
    skip_num: int
    request_type: SearchType
    game_name: str
    profile_id: int
    partner_id: int
    email: str | None = None
    nick: str | None = None
    uniquenick: str | None = None
    firstname: str | None = None
    lastname: str | None = None
    icquin: str | None = None


class SearchUniqueRequest(RequestBase):
    uniquenick: str
    namespace_ids: list[int]


class UniqueSearchRequest(RequestBase):
    preferred_nick: str
    game_name: str


from pydantic import EmailStr


class ValidRequest(RequestBase):
    email: EmailStr


class PMatchRequest(RequestBase):
    actor_id: int
    product_id: int | None = None
    game_name: str = ""


class ProfileListRequest(RequestBase):
    target_id: int
    limit: int
    ticket: str = ""
