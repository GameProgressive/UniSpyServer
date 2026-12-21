from pydantic import Field, field_validator

from .base import RequestBase
from .channel import (
    ChannelMessageRequestBase,
    ChannelRequestBase,
)
from .enums import (
    GetKeyRequestType,
    LoginRequestType,
    ModeRequestType,
    SearchOption,
    TopicRequestType,
    WhoRequestType,
)
from .modes import ModeChange, PolicyProperties


class CdkeyRequest(RequestBase):
    cdkey: str


class CryptRequest(RequestBase):
    version_id: str
    gamename: str


class InviteRequest(RequestBase):
    channel_name: str
    nick_name: str


class ListRequest(RequestBase):
    option: SearchOption = SearchOption.Channel
    filter: str = "*"
    include_channel_keys: bool = False
    max_number_of_channels: int | None = Field(default=None, ge=0)


class ListLimitRequest(ListRequest):
    max_number_of_channels: int = Field(ge=0)


class LoginPreAuthRequest(RequestBase):
    game_name: str = ""
    auth_token: str
    partner_challenge: str


class LoginRequest(RequestBase):
    request_type: LoginRequestType
    namespace_id: int
    nick_name: str | None = None
    email: str | None = None
    unique_nick: str | None = None
    password_hash: str


INVALID_CHARS = "#@$%^&()~"


class NickRequest(RequestBase):
    nick_name: str

    @field_validator("nick_name")
    def validate_nick_name(cls, value: str) -> str:
        invalid = set(value) & set(INVALID_CHARS)
        if invalid:
            raise ValueError(f"Invalid characters: {', '.join(sorted(invalid))}")
        return value


class PingRequest(RequestBase):
    pass


class PongRequest(RequestBase):
    echo_message: str


class QuitRequest(RequestBase):
    reason: str


class RegisterNickRequest(RequestBase):
    namespace_id: int
    unique_nick: str
    cdkey: str


class SetKeyRequest(RequestBase):
    key_values: dict[str, str]


class UserIPRequest(RequestBase):
    pass


class UserRequest(RequestBase):
    user_name: str
    local_ip_address: str
    server_name: str


class WhoIsRequest(RequestBase):
    nick_name: str


class WhoRequest(RequestBase):
    request_type: WhoRequestType
    channel_name: str | None
    nick_name: str | None


class GetKeyRequest(RequestBase):
    is_get_all_user: bool = False
    nick_name: str
    cookie: str
    unknown_cmd_param: str
    keys: list[str]


class GetChannelKeyRequest(ChannelRequestBase):
    """
    sprintf(buffer, "GETCHANKEY %s %s 0 :", channel, cookie);
    """

    cookie: str
    keys: list


class GetCKeyRequest(ChannelRequestBase):
    """
    sprintf(buffer, "GETCKEY %s %s %s 0 :", channel, nick, cookie);
    """

    nick_name: str | None
    cookie: str
    keys: list
    request_type: GetKeyRequestType


class GetUdpRelayRequest(ChannelRequestBase):
    remote_relay: bool = False
    relay_key: int = Field(default=0, ge=0, le=2147483646)


class JoinRequest(ChannelRequestBase):
    profile_id: int | None = None
    password: str | None = None


class KickRequest(ChannelRequestBase):
    kickee_nick_name: str
    reason: str = Field(default="Kicked", pattern=r"^[^\r\n\x00]*$")


class ModeRequest(ChannelRequestBase):
    request_type: ModeRequestType
    changes: list[ModeChange] = Field(default_factory=list)


class NamesRequest(ChannelRequestBase):
    pass


class PartRequest(ChannelRequestBase):
    reason: str


class SetChannelKeyRequest(ChannelRequestBase):
    """
    sprintf(buffer, "SETCHANKEY %s :", channel);
    BCAST is broadcast flag
    """

    key_values: dict[str, str]
    is_broadcast: bool
    cookie: str | None


class SetCKeyRequest(ChannelRequestBase):
    """
    sprintf(buffer, "SETCKEY %s %s :", channel, user);
    BCAST is broadcast flag
    """

    nick_name: str
    cookie: str | None
    is_broadcast: bool
    key_values: dict[str, str]


class SetGroupRequest(ChannelRequestBase):
    group_name: str


class TopicRequest(ChannelRequestBase):
    channel_topic: str | None
    request_type: TopicRequestType


class AtmRequest(ChannelMessageRequestBase):
    pass


class NoticeRequest(ChannelMessageRequestBase):
    pass


class PrivateRequest(ChannelMessageRequestBase):
    pass


class UtmRequest(ChannelMessageRequestBase):
    pass


from typing import Literal

from pydantic import UUID4, BaseModel


class WebsocketIpBindRequest(BaseModel):
    server_id: UUID4
    client_ip_address: str
    client_ws_address: str


class ControlRequest(BaseModel):
    action: Literal[
        "count_users",
        "lookup_user",
        "register_nick",
        "authorize_operator",
        "disconnect_user",
        "rename_group",
        "set_channel_policy",
        "list_channel_policies",
        "delete_channel_policy",
        "set_user_policy",
        "list_user_policies",
        "delete_user_policy",
    ]
    target: str = ""
    namespace: int | None = Field(default=None, ge=0, le=2147483647)
    group_name: str = ""
    reason: str = ""
    email: str = ""
    grant: str = Field(default="", repr=False)
    policy_id: int | None = None
    properties: PolicyProperties = Field(default_factory=PolicyProperties)
    profile_id: int | None = None
    operator_id: int | None = None
