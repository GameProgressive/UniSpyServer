from ..abstractions.contracts import (
    LoginResponseBase,
)
from .requests import (
    LoginProfileRequest,
)
from .results import (
    CreateUserAccountResult,
    LoginUniqueNickResult,
    LoginRemoteAuthResult,
    LoginProfileResult,
    LoginPs3CertResult,
)


class LoginProfileResponse(LoginResponseBase):
    _request: LoginProfileRequest
    _result: LoginProfileResult

    def __init__(self, result: LoginProfileResult) -> None:
        assert isinstance(result, LoginProfileResult)
        super().__init__(result)


class LoginPs3CertResponse(LoginResponseBase):
    _result: LoginPs3CertResult

    def __init__(self, result: LoginPs3CertResult) -> None:
        assert isinstance(result, LoginPs3CertResult)
        super().__init__(result)

    def build(self) -> None:
        self._content.add("responseCode", self._result.response_code)
        self._content.add("authToken", self._result.auth_token)
        self._content.add("partnerChallenge", self._result.partner_challenge)
        super().build()


class LoginRemoteAuthResponse(LoginResponseBase):
    _result: LoginRemoteAuthResult

    def __init__(self, result: LoginRemoteAuthResult) -> None:
        assert isinstance(result, LoginRemoteAuthResult)
        super().__init__(result)


class LoginUniqueNickResponse(LoginResponseBase):
    _result: LoginUniqueNickResult

    def __init__(self, result: LoginUniqueNickResult) -> None:
        assert isinstance(result, LoginUniqueNickResult)
        super().__init__(result)


class CreateUserAccountResponse(LoginResponseBase):
    _result: CreateUserAccountResult

    def __init__(self, result: CreateUserAccountResult) -> None:
        assert isinstance(result, CreateUserAccountResult)
        super().__init__(result)
