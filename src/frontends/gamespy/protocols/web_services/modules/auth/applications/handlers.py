from frontends.gamespy.protocols.web_services.abstractions.contracts import RequestBase

from ..abstractions.handler import (
    CmdHandlerBase,
)
from ..contracts.requests import (
    CreateUserAccountRequest,
    LoginFacebookRequest,
    LoginProfileRequest,
    LoginPs3CertRequest,
    LoginRemoteAuthRequest,
    LoginUniqueNickRequest,
)
from ..contracts.responses import (
    CreateUserAccountResponse,
    LoginFacebookResponse,
    LoginProfileResponse,
    LoginPs3CertResponse,
    LoginRemoteAuthResponse,
    LoginUniqueNickResponse,
)
from ..contracts.results import (
    CreateUserAccountResult,
    LoginFacebookResult,
    LoginProfileResult,
    LoginPs3CertResult,
    LoginRemoteAuthResult,
    LoginUniqueNickResult,
)
from .client import (
    Client,
)


class LoginProfileHandler(CmdHandlerBase):
    _request: LoginProfileRequest
    _result: LoginProfileResult

    def __init__(self, client: Client, request: RequestBase) -> None:
        super().__init__(client, request)
        self._result_cls = LoginProfileResult
        self._response_cls = LoginProfileResponse

    def _data_operate(self) -> None:
        import hashlib

        super()._data_operate()
        self._result.cdkey_hash = hashlib.md5(
            (self._request.cdkey or "").encode(), usedforsecurity=False
        ).hexdigest()


class LoginPs3CertHandler(CmdHandlerBase):
    _request: LoginPs3CertRequest
    _result: LoginPs3CertResult
    _response: LoginPs3CertResponse

    def __init__(self, client: Client, request: LoginPs3CertRequest) -> None:
        super().__init__(client, request)


class LoginRemoteAuthHandler(CmdHandlerBase):
    _request: LoginRemoteAuthRequest
    _result: LoginRemoteAuthResult
    _response: LoginRemoteAuthResponse

    def __init__(self, client: Client, request: LoginRemoteAuthRequest) -> None:
        super().__init__(client, request)
        self._result_cls = LoginRemoteAuthResult
        self._response_cls = LoginRemoteAuthResponse

    def _data_operate(self) -> None:
        import hashlib
        from frontends.verification.local import credential

        super()._data_operate()
        key = credential("web_cdkey", str(self._result.profile_id))
        self._result.cdkey_hash = hashlib.md5(
            key.encode(), usedforsecurity=False
        ).hexdigest()


class LoginUniqueNickHandler(CmdHandlerBase):
    _request: LoginUniqueNickRequest
    _result: LoginUniqueNickResult
    _response: LoginUniqueNickResponse

    def __init__(self, client: Client, request: LoginUniqueNickRequest) -> None:
        super().__init__(client, request)


class CreateUserAccountHandler(CmdHandlerBase):
    _request: CreateUserAccountRequest
    _result: CreateUserAccountResult
    _response: CreateUserAccountResponse

    def __init__(self, client: Client, request: CreateUserAccountRequest) -> None:
        assert isinstance(request, CreateUserAccountRequest)
        super().__init__(client, request)


class LoginFacebookHandler(CmdHandlerBase):
    _request: LoginFacebookRequest
    _result: LoginFacebookResult
    _response: LoginFacebookResponse
