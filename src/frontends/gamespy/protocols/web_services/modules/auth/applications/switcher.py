from frontends.gamespy.library.abstractions.handler import CmdHandlerBase
from frontends.gamespy.library.network.http_data import HttpData
from frontends.gamespy.protocols.web_services.applications import switcher as web

from ..contracts.requests import (
    CreateUserAccountRequest,
    LoginFacebookRequest,
    LoginProfileRequest,
    LoginPs3CertRequest,
    LoginRemoteAuthRequest,
    LoginUniqueNickRequest,
)
from .handlers import (
    CreateUserAccountHandler,
    LoginFacebookHandler,
    LoginProfileHandler,
    LoginPs3CertHandler,
    LoginRemoteAuthHandler,
    LoginUniqueNickHandler,
)


class Switcher(web.Switcher):
    def _create_cmd_handlers(
        self, name: str, raw_request: HttpData
    ) -> CmdHandlerBase | None:
        match name:
            case "LoginPs3Cert" | "LoginPs3CertWithGameId":
                return LoginPs3CertHandler(
                    self._client, LoginPs3CertRequest.gs_parse(raw_request)
                )
            case "LoginFacebook":
                return LoginFacebookHandler(
                    self._client, LoginFacebookRequest.gs_parse(raw_request)
                )
            case "LoginProfile" | "LoginProfileWithGameId":
                return LoginProfileHandler(
                    self._client, LoginProfileRequest.gs_parse(raw_request)
                )
            case "LoginRemoteAuth" | "LoginRemoteAuthWithGameId":
                return LoginRemoteAuthHandler(
                    self._client, LoginRemoteAuthRequest.gs_parse(raw_request)
                )
            case "LoginUniqueNick" | "LoginUniqueNickWithGameId":
                return LoginUniqueNickHandler(
                    self._client, LoginUniqueNickRequest.gs_parse(raw_request)
                )
            case "CreateUserAccount":
                return CreateUserAccountHandler(
                    self._client, CreateUserAccountRequest.gs_parse(raw_request)
                )
