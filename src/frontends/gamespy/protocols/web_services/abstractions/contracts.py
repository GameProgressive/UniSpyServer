import xmltodict
from pydantic import Field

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


class SoapAction(lib.HttpData):
    """Decoded dispatch input. Keep headers for local ticket and game ID checks."""

    command_name: str
    fields: dict[str, object] = Field(repr=False, exclude=True)

    @classmethod
    def decode(cls, request: lib.HttpData) -> "SoapAction":
        envelope = remove_namespace(xmltodict.parse(request.body))
        if not isinstance(envelope, dict) or not isinstance(envelope.get("Envelope"), dict):
            raise ValueError("Expected a SOAP envelope")
        body = envelope["Envelope"].get("Body")
        if not isinstance(body, dict):
            raise ValueError("Expected a SOAP body")
        actions = [key for key in body if not key.startswith("@")]
        if len(actions) != 1 or not isinstance(body[actions[0]], dict):
            raise ValueError("Expected one SOAP action")
        name = actions[0]
        return cls(
            path=request.path,
            headers=request.headers,
            body="",
            command_name=name,
            fields=body[name],
        )


class RequestBase(shared.RequestBase, lib.RequestBase):
    request_dict: dict[str, object] = Field(
        default_factory=dict, exclude=True, repr=False
    )

    def parsed_fields(self) -> dict:
        """Carry local fields through intermediate models without serializing them."""
        return {**self.model_dump(), "request_dict": self.request_dict.copy()}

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
        # Direct parser callers can still supply HttpData without a switcher.
        if not isinstance(raw_request, SoapAction):
            raw_request = SoapAction.decode(raw_request)
        data = RequestBase(
            command_name=raw_request.command_name, request_dict=raw_request.fields
        )
        headers = {k.lower(): v for k, v in (raw_request.headers or {}).items()}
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
