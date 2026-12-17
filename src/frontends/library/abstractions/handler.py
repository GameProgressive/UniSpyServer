from typing import final

import core.contracts.base as core
from core.exceptions.general import UniSpyException

from ..network.backend_client import backend
from ..network.envelope import request_body
from ..recorder import recorder
from .client import ClientBase
from .contracts import (
    RequestBase,
    ResponseBase,
    ResultBase,
)


class CmdHandlerBase:
    """Forward validated commands and build responses declared by each handler."""

    _client: ClientBase
    _request: RequestBase
    _result: ResultBase | None
    _response: ResponseBase | None
    _result_cls: type[ResultBase] | None
    _response_cls: type[ResponseBase] | None
    _debug: bool = False
    _is_uploading: bool
    _is_fetching: bool
    _exceptions_mapping: dict[str, type[UniSpyException]] = {}
    _temp_data: dict

    def __init__(self, client: "ClientBase", request: "RequestBase") -> None:
        assert issubclass(type(client), ClientBase)
        assert issubclass(type(request), RequestBase)
        self._result = None
        self._response = None
        self._client = client
        self._request = request
        self._get_property_types()
        self._get_exception_mappings()
        self._set_fetching()

    def _set_fetching(self):
        self._is_uploading = True
        self._is_fetching = self._result_cls is not None

    def _get_exception_mappings(self) -> None:
        if (
            "_exceptions_mapping" in type(self).__annotations__
            and not self._exceptions_mapping
        ):
            raise UniSpyException("Missing handler exception mapping")

    def _get_property_types(self) -> None:
        """Read only the annotations declared on the concrete handler."""
        annotations = type(self).__annotations__
        self._result_cls = annotations.get("_result")
        self._response_cls = annotations.get("_response")

        if self._result_cls is ResultBase:
            self._result_cls = None
        if self._response_cls is ResponseBase:
            self._response_cls = None

    def handle(self) -> None:
        try:
            recorder.event(
                "command",
                command=type(self).__name__,
                payload=getattr(self, "_request", None),
            )
            self._run_command()
        except Exception as ex:
            recorder.error(ex)
            self._handle_exception(ex)

    def _run_command(self) -> None:
        self._log_current_class()
        self._request_check()
        if self._collect_only():
            return
        self._data_operate()
        recorder.event("result", payload=getattr(self, "_result", None))
        self._response_construct()
        if self._response is None:
            return
        self._response_send()

    def _collect_only(self) -> bool:
        from core.configs import CONFIG

        return CONFIG.unittest.is_collect_request

    def _request_check(self) -> None:
        """Hook for protocol-specific checks before forwarding a request."""

    def _data_operate(self) -> None:
        if self._is_uploading:
            self._prepare_data()
            self._upload_data()
            if self._is_fetching:
                self._fetch_data()

    def _prepare_data(self):
        info = core.ClientInfo(
            client_ip=self._client.connection.remote_ip,
            server_id=self._client.server_config.server_id,
            client_port=self._client.connection.remote_port,
        )
        data = self._request.model_dump(mode="json")
        # Legacy models require the field. Send only HTTP metadata or a command enum.
        if "raw_request" in data:
            from enum import Enum

            if isinstance(data["raw_request"], dict):
                data["raw_request"]["body"] = ""
            elif not isinstance(self._request.raw_request, Enum):
                data["raw_request"] = ""
        self._temp_data = request_body(info, data)

    def _get_url(self) -> str:
        from core.configs import CONFIG

        config = self._client.server_config
        return f"{CONFIG.frontend.backend.http_url}/{config.protocol}/{config.server_name}/{type(self).__name__}"

    @final
    def _upload_data(self):
        self._url = self._get_url()
        self._client.log_network_upload(f"[{self._url}] POST")
        status, result = backend.post_json(self._url, json=self._temp_data)
        if status not in (200, 450, 500):
            raise UniSpyException(f"Unexpected backend status {status}")
        self._http_result = result
        self._client.log_network_fetch(f"[{self._url}] {status}")
        if status == 450:
            self._handle_unispy_error()
        elif status == 500:
            self._handle_general_error()

    def _handle_unispy_error(self):
        name = self._http_result.get("exception_name")
        data = self._http_result.get("exception_data")
        cls = self._exceptions_mapping.get(name) if isinstance(name, str) else None
        if cls is None or not isinstance(data, dict):
            self._client.log_warn("Unknown or missing backend exception")
            raise UniSpyException(self._http_result.get("message") or "Backend error")
        try:
            error = cls.from_dict(data)
        except (ValueError, TypeError) as exc:
            raise UniSpyException("Invalid backend exception data") from exc
        raise error

    def _handle_general_error(self):
        raise UniSpyException(self._http_result["message"])

    @final
    def _fetch_data(self):
        if self._result_cls is None:
            raise UniSpyException("Missing backend result type")

        assert issubclass(self._result_cls, ResultBase)
        if "result" not in self._http_result:
            raise UniSpyException("Backend response is missing the result")
        self._result = self._result_cls(**self._http_result["result"])

    def _response_construct(self) -> None:
        if self._response_cls is not None:
            if self._result is None:
                raise UniSpyException(
                    "result instance is required for response construction"
                )
            self._response = self._response_cls(result=self._result)

    def _response_send(self) -> None:
        assert isinstance(self._response, ResponseBase)
        self._client.send(self._response)

    def _handle_exception(self, ex: Exception) -> None:
        from ..exceptions.general import handle_exception

        handle_exception(ex, self._client)

    @final
    def _log_current_class(self) -> None:
        if self._client is None:
            from core.log_manager import GLOBAL_LOGGER

            GLOBAL_LOGGER.debug(f"=> <{self.__class__.__name__}>")
        else:
            self._client.log_current_class(self)
