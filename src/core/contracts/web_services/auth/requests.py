from pydantic import Field

from .base import (
    RequestBase,
)
from .enums import (
    CommandName,
)


class LoginProfileRequest(RequestBase):
    email: str
    nick: str
    password: str
    cdkey: str | None
    command_name: CommandName


class LoginPs3CertRequest(RequestBase):
    ps3_cert: str = Field(default="", exclude=True, repr=False)
    npticket: str = Field(default="", exclude=True, repr=False)


class LoginFacebookRequest(RequestBase):
    valid_fields: bool


class LoginRemoteAuthRequest(RequestBase):
    auth_token: str
    challenge: str


class LoginUniqueNickRequest(RequestBase):
    uniquenick: str
    password: str


class CreateUserAccountRequest(RequestBase):
    grant_envelope: str = ""
    email: str
    nick: str
    uniquenick: str
    password: str
