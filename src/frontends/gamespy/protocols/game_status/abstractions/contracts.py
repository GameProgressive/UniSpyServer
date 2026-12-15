import core.contracts.game_status.base as shared
import frontends.gamespy.library.abstractions.contracts as lib
from core.contracts.game_status.base import ResultBase as ResultBase
from frontends.gamespy.library.extentions.gamespy_utils import convert_to_key_value


class RequestBase(shared.RequestBase, lib.RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "RequestBase":
        assert isinstance(raw_request, str)
        data = lib.RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        request_dict = convert_to_key_value(raw_request)
        data_dict["command_name"] = next(iter(request_dict))
        data_dict["request_dict"] = request_dict
        data_dict["local_id"] = request_dict.get("lid") or request_dict.get("id")
        data = RequestBase(**data_dict)
        return data

    @staticmethod
    def convert_game_data_to_key_values(game_data: str):
        assert isinstance(game_data, str)
        game_data = game_data.replace("\u0001", "\\")
        convert_to_key_value(game_data)


class ResponseBase(lib.ResponseBase):
    _request: RequestBase
    _result: ResultBase
    sending_buffer: str
