from datetime import datetime
from typing import Generic, TypeVar, final

from pydantic import BaseModel

from .base import (
    ResultBase,
)
from .enums import (
    GPStatusCode,
    LoginType,
)
from .social import BuddyEventsResult

# region General


class KeepAliveResult(ResultBase):
    pass


class LoginData(BaseModel):
    user_id: int
    profile_id: int
    subprofile_id: int
    nick: str
    email: str
    unique_nick: str
    password_hash: str
    email_verified_flag: bool
    banned_flag: bool
    namespace_id: int


class LoginResult(ResultBase):
    presence: BuddyEventsResult | None = None
    server_proof: str | None = None
    remote_auth_ids: bool = False
    login_ticket: str | None = None
    data: LoginData
    user_data: str
    type: LoginType
    partner_id: int
    user_challenge: str
    subprofile_id: int


class NewUserResult(ResultBase):
    user_id: int
    profile_id: int


# region Buddy


class AddBuddyResult(ResultBase):
    sender_id: int
    timestamp: int
    signature: str


class BlockListResult(ResultBase):
    profile_ids: list[int]
    operation_id: int


class BuddyListResult(ResultBase):
    profile_ids: list[int]


# region Buddy Message
class BuddyMessageDataBase(BaseModel):
    from_profile_id: int
    date: datetime


Messages = TypeVar("Messages", bound=list[BuddyMessageDataBase])


class BuddyMessageResultBase(ResultBase, Generic[Messages]):
    data: Messages


@final
class BuddyMessageResult(BuddyMessageResultBase):
    class BuddyMessageData(BuddyMessageDataBase):
        message: str

    data: list[BuddyMessageData]


@final
class BuddyMessageUTMResult(BuddyMessageResultBase):
    class BuddyMessageUTMData(BuddyMessageDataBase):
        message: str

    data: list[BuddyMessageUTMData]


@final
class BuddyMessageFriendAddResult(BuddyMessageResultBase):
    class BuddyMessageFriendAddData(BuddyMessageDataBase):
        message: str
        signature: str
        """
        todo check whether need 32 byte str
        """

    data: list[BuddyMessageFriendAddData]


@final
class BuddyMessageAuthResult(BuddyMessageResultBase):
    pass


@final
class BuddyMessageRevokResult(BuddyMessageResultBase):
    pass


@final
class StatusInfoResult(ResultBase):
    profile_id: int
    product_id: int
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


@final
class StatusResult(ResultBase):
    status_string: str
    location_string: str
    current_status: GPStatusCode


# class NewUserResult()


# region Profile


@final
class GetProfileData(BaseModel):
    nick: str
    profile_id: int
    unique_nick: str
    email: str
    extra_infos: dict


@final
class GetProfileResult(ResultBase):
    user_profile: GetProfileData


@final
class NewProfileResult(ResultBase):
    profile_id: int


@final
class RegisterNickResult(ResultBase):
    pass


@final
class RegisterCDKeyResult(ResultBase):
    pass
