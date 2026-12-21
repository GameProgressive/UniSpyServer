from typing import Any

from pydantic import BaseModel, ConfigDict

import core.contracts.presence_search_player.requests as psp

from .base import (
    RequestBase,
)
from .enums import (
    CommandName,
    GPStatusCode,
    LoginType,
    SdkRevisionType,
)
from .proof import SERVER_CHALLENGE


class ExtraInfo(BaseModel):
    location: str | None = None
    firstname: str | None = None
    lastname: str | None = None
    publicmask: int | None = None
    latitude: float | None = None
    longitude: float | None = None
    aim: str | None = None
    picture: int | None = None
    occupationid: int | None = None
    incomeid: int | None = None
    industryid: int | None = None
    marriedid: int | None = None
    childcount: int | None = None
    interests1: int | None = None
    ownership1: int | None = None
    connectiontype: int | None = None
    sex: int | None = None
    zipcode: str | None = None
    countrycode: str | None = None
    homepage: str | None = None
    birthday: int | None = None
    birthmonth: int | None = None
    birthyear: int | None = None
    icquin: int | None = None
    quietflags: int | None = None
    streetaddr: str | None = None
    streeaddr: str | None = None
    city: str | None = None
    cpubrandid: int | None = None
    cpushpeed: int | None = None
    memory: int | None = None
    videocard1string: str | None = None
    videocard1ram: int | None = None
    videocard2string: str | None = None
    videocard2ram: int | None = None
    subscription: int | None = None
    adminrights: int | None = None
    model_config = ConfigDict(extra="allow")


class KeepAliveRequest(RequestBase):
    pass


SDK_MAPPING: list[SdkRevisionType] = [
    SdkRevisionType.GPINEW_AUTH_NOTIFICATION,
    SdkRevisionType.GPINEW_REVOKE_NOTIFICATION,
    SdkRevisionType.GPINEW_STATUS_NOTIFICATION,
    SdkRevisionType.GPINEW_LIST_RETRIEVAL_ON_LOGIN,
    SdkRevisionType.GPIREMOTE_AUTH_IDS_NOTIFICATION,
    SdkRevisionType.GPINEW_CD_KEY_REGISTRATION,
]


class SdkRevisionRequest(RequestBase):
    user_id: int
    profile_id: int
    subprofile_id: int
    namespace_id: int
    sdk_revision: list[SdkRevisionType]


class LoginRequest(RequestBase):
    platform_code: str = ""
    issued_token: str = ""
    # Filled by the frontend, never parsed from the client packet.
    local_candidate: str = ""
    server_challenge: str = SERVER_CHALLENGE
    user_challenge: str
    response: str
    user_data: str
    unique_nick: str | None = None
    namespace_id: int | None = None
    auth_token: str | None = None
    nick: str | None = None
    email: str | None = None
    user_id: int | None = None
    profile_id: int | None = None
    product_id: int
    type: LoginType
    sdk_revision: list[SdkRevisionType] = [SdkRevisionType.UNKNOWN]
    game_port: int
    partner_id: int
    """
    partner id default is 0
    """
    game_name: str
    quiet_mode_flags: int = 0
    firewall: bool | None = None

    def model_post_init(self, context: Any) -> None:
        super().model_post_init(context)
        if self.type == LoginType.AUTH_TOKEN:
            # A new SDK client typically knows neither its user nor profile ID.
            if not self.auth_token or self.user_data != self.auth_token:
                raise ValueError("invalid authentication token")
        if self.type == LoginType.NICK_EMAIL:
            if self.nick is None or self.email is None or self.namespace_id is None:
                raise ValueError("nick or email is missing")
        if self.type == LoginType.UNIQUENICK_NAMESPACE_ID:
            if self.unique_nick is None or self.namespace_id is None:
                raise ValueError("uniquenick or namespace is missing")


class SessionRequest(RequestBase):
    # Filled from the authenticated connection, never read from wire fields.
    ticket: str = ""


class LogoutRequest(SessionRequest):
    subprofile_id: int


class NewUserRequest(psp.NewUserRequest, RequestBase):
    command_name: CommandName


class BuddyRequestBase(SessionRequest):
    profile_id: int
    namespace_id: int
    operation_id: int


class BuddyListRetriveRequest(BuddyRequestBase):
    pass


class BlockListRetriveRequest(BuddyRequestBase):
    pass


class BuddyMessageFriendAddRequest(BuddyRequestBase):
    """
    retrive add buddy request message
    """

    pass


class BuddyMessageRequest(BuddyRequestBase):
    """
    retrive friend message
    """

    pass


class AuthAddBuddyRequest(SessionRequest):
    """
    verify the friend add request after the client accept the friend invitation
    """

    subprofile_id: int
    receiver_profile_id: int
    sig: str
    auto_sync: bool


class AddBuddyRequest(SessionRequest):
    target_profile_id: int
    subprofile_id: int
    reason: str
    signature: str | None
    """
    Added a sync requested value that tells the backend to automatically add me and my friend
    """


class DelBuddyRequest(RequestBase):
    target_profile_id: int
    subprofile_id: int


class InviteToRequest(RequestBase):
    product_id: int
    subprofile_id: int
    """the invite target profile id"""


class StatusInfoRequest(RequestBase):
    namespace_id: int
    profile_id: int
    status_state: str
    buddy_ip: str
    host_ip: str
    host_private_ip: str
    query_report_port: int
    host_port: int
    session_flags: str
    rich_status: str
    game_type: str
    game_variant: str
    game_map_name: str
    quiet_mode_flags: str
    raw_request: str | None


class BuddyStatusRetrieveRequest(SessionRequest):
    profile_id: int
    namespace_id: int


class StatusRequest(SessionRequest):
    current_status: GPStatusCode
    location_string: str
    status_string: str
    subprofile_id: int
    operation_id: int | None = None


class AddBlockRequest(SessionRequest):
    target_profile_id: int
    subprofile_id: int


class RemoveBlockRequest(SessionRequest):
    subprofile_id: int
    target_profile_id: int


class GetProfileRequest(RequestBase):
    profile_id: int
    subprofile_id: int


class NewProfileRequest(RequestBase):
    is_replace: bool
    subprofile_id: int
    new_nick: str
    old_nick: str | None


class RegisterCDKeyRequest(RequestBase):
    subprofile_id: int
    cdkey_enc: str


class RegisterNickRequest(RequestBase):
    unique_nick: str
    subprofile_id: int
    partner_id: int


class UpdateProfileRequest(RequestBase):
    subprofile_id: int
    partner_id: int
    extra_infos: ExtraInfo


class UpdateUserInfoRequest(RequestBase):
    extra_infos: ExtraInfo
    subprofile_id: int


class AuthRequest(RequestBase):
    nick: str
    sig: str


class SocialRequest(RequestBase):
    """Social command fields prepared by the device."""

    quiet_flags: int = 0
    products: list[int] = []

    grant_envelope: str = ""
    password_hash: str | None = None
