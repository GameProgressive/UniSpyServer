import core.contracts.presence_search_player.base as shared
import frontends.gamespy.library.abstractions.contracts as lib
from core.contracts.presence_search_player.base import ResultBase as ResultBase
from frontends.gamespy.library.extentions.gamespy_utils import convert_to_key_value


class RequestBase(shared.RequestBase, lib.RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "RequestBase":
        data = lib.RequestBase.gs_parse(raw_request)
        # Native SDK requests include an empty command value. Rust also accepts
        # the compact form with the first key directly after the command.
        prefix = "\\pmatch\\"
        if raw_request.startswith(prefix) and not raw_request.startswith(prefix + "\\"):
            raw_request = prefix + "\\" + raw_request[len(prefix) :]
        request_dict = convert_to_key_value(raw_request)
        data_dict = data.model_dump()
        data_dict["request_dict"] = request_dict
        data_dict["command_name"] = next(iter(request_dict))
        data_dict["operation_id"] = request_dict.get("id", 0)
        data_dict["namespace_id"] = request_dict.get("namespaceid", 0)
        data = RequestBase(**data_dict)
        return data


class ResponseBase(lib.ResponseBase):
    _result: ResultBase
    sending_buffer: str
