from .base import (
    LoginResultBase,
    ResultBase,
)
from .enums import CommandName


class LoginProfileResult(LoginResultBase):
    pass


class ProviderResult(ResultBase):
    command_name: CommandName


class LoginPs3CertResult(ProviderResult):
    pass


class LoginFacebookResult(ProviderResult):
    response_message: str


class LoginRemoteAuthResult(LoginResultBase):
    pass


class LoginUniqueNickResult(LoginResultBase):
    pass


class CreateUserAccountResult(LoginResultBase):
    pass


# region Exception
