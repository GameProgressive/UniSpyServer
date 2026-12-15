from core.contracts.web_services.auth.base import (
    RequestBase,
)
from core.contracts.web_services.auth.enums import (
    CommandName,
)


class LoginProfileRequest(RequestBase):
    email: str
    nick: str
    password: str
    cdkey: str | None
    command_name: CommandName


class LoginPs3CertRequest(RequestBase):
    ps3_cert: str
    npticket: str


class LoginRemoteAuthRequest(RequestBase):
    auth_token: str
    challenge: str


class LoginUniqueNickRequest(RequestBase):
    uniquenick: str
    password: str


class CreateUserAccountRequest(RequestBase):
    email: str
    nick: str
    uniquenick: str
    password: str
