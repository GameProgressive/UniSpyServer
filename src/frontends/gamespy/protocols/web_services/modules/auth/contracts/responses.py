from xml.etree import ElementTree as ET

from frontends.gamespy.library.network.http_data import HttpData
from frontends.gamespy.protocols.web_services.abstractions.contracts import ResponseBase

from ..abstractions.contracts import (
    NAMESPACE,
    LoginResponseBase,
)
from .requests import (
    LoginProfileRequest,
)
from .results import (
    CreateUserAccountResult,
    LoginFacebookResult,
    LoginProfileResult,
    LoginPs3CertResult,
    LoginRemoteAuthResult,
    LoginUniqueNickResult,
    ProviderResult,
)


class LoginProfileResponse(LoginResponseBase):
    _request: LoginProfileRequest
    _result: LoginProfileResult

    def __init__(self, result: LoginProfileResult) -> None:
        assert isinstance(result, LoginProfileResult)
        super().__init__(result)


class ProviderResponse(ResponseBase):
    _result: ProviderResult

    def __init__(self, result: ProviderResult) -> None:
        super().__init__(result)

    def build(self) -> None:
        action = self._result.command_name.value
        envelope = ET.Element(
            "soap:Envelope", {"xmlns:soap": "http://schemas.xmlsoap.org/soap/envelope/"}
        )
        body = ET.SubElement(envelope, "soap:Body")
        response = ET.SubElement(body, action + "Response", {"xmlns": NAMESPACE})
        node = ET.SubElement(response, action + "Result")
        ET.SubElement(node, "responseCode").text = (
            "0" if self._result.outcome == "ok" else "7"
        )
        if isinstance(self._result, LoginFacebookResult):
            ET.SubElement(node, "responseMsg").text = (
                "Provider verification is unavailable"
                if self._result.outcome == "unavailable"
                else "Invalid Facebook request"
            )
        xml = ET.tostring(envelope, encoding="unicode")
        self.sending_buffer = HttpData(
            path=None,
            headers={
                "Content-Type": "text/xml; charset=utf-8",
                "Content-Length": len(xml.encode()),
            },
            body=xml,
        )


class LoginPs3CertResponse(ProviderResponse):
    _result: LoginPs3CertResult

    def __init__(self, result: LoginPs3CertResult) -> None:
        super().__init__(result)


class LoginFacebookResponse(ProviderResponse):
    _result: LoginFacebookResult

    def __init__(self, result: LoginFacebookResult) -> None:
        super().__init__(result)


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
