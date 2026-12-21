import xmltodict

import core.contracts.web_services.base as shared
import frontends.gamespy.library.abstractions.contracts as lib
from core.contracts.web_services.base import ResultBase as ResultBase

from ..aggregates.soap_envelop import (
    SoapEnvelop,
)


def remove_namespace(data) -> list | dict:
    if isinstance(data, dict):
        return {
            key.split(":")[-1]: remove_namespace(value) for key, value in data.items()
        }
    elif isinstance(data, list):
        return [remove_namespace(item) for item in data]
    else:
        return data


class RequestBase(shared.RequestBase, lib.RequestBase):
    @property
    def str_mapping(self) -> dict[str, str]:
        """
        type checking trick
        """
        return self.request_dict  # type: ignore

    @property
    def int_mapping(self) -> dict[str, int]:
        """
        type checking trick
        """
        return self.request_dict  # type: ignore

    @property
    def list_mapping(self) -> dict[str, list]:
        """
        type checking trick
        """
        return self.request_dict  # type: ignore

    @property
    def dict_mapping(self) -> dict[str, dict]:
        """
        type checking trick
        """
        return self.request_dict  # type: ignore

    @staticmethod
    def gs_parse(raw_request: lib.HttpData) -> "RequestBase":
        data = lib.RequestBase.gs_parse(raw_request)
        parsed_data = xmltodict.parse(raw_request.body)
        processed_data = remove_namespace(parsed_data)
        assert isinstance(processed_data, dict)
        body = processed_data["Envelope"]["Body"]
        actions = [key for key in body if not key.startswith("@")]
        if len(actions) != 1:
            raise ValueError("Expected one SOAP action")
        data.command_name = actions[0]
        headers = {k.lower(): v for k, v in (raw_request.headers or {}).items()}
        data.raw_request = raw_request.model_copy(
            update={"body": "", "headers": {}, "path": None}
        )
        request_dict = body[data.command_name]
        data = RequestBase(**data.model_dump(), request_dict=request_dict)
        token = headers.get("sessiontoken")
        if isinstance(token, str):
            data.session_token = token
        data.competition = (
            "competitionservice/" in (raw_request.path or "").lower()
            or data.command_name == "SubmitReport"
        )
        return data


class ResponseBase(lib.ResponseBase):
    _content: SoapEnvelop
    """
    Soap envelope content, should be initialized in response sub class
    """
    _result: ResultBase
    sending_buffer: lib.HttpData

    def __init__(self, result: ResultBase) -> None:
        assert issubclass(type(result), ResultBase)
        super().__init__(result)
        self._content = SoapEnvelop(f"{self._result.command_name.value}Result")

    def build(self) -> None:
        self.sending_buffer = lib.HttpData(
            path=None, headers=self._result.headers, body=str(self._content)
        )
