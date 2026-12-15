import core.contracts.server_browser.v1.base as shared
import frontends.gamespy.library.abstractions.contracts as lib
from core.contracts.server_browser.v1.base import ResultBase as ResultBase
from frontends.gamespy.library.extentions.gamespy_utils import convert_to_key_value


class RequestBase(shared.RequestBase, lib.RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "RequestBase":
        data = lib.RequestBase.gs_parse(raw_request)
        request_dict = convert_to_key_value(raw_request)
        data_dict = data.model_dump()
        data_dict["command_name"] = next(iter(request_dict))
        data_dict["request_dict"] = request_dict

        data = RequestBase(**data_dict)
        return data


class ResponseBase(lib.ResponseBase):
    pass
