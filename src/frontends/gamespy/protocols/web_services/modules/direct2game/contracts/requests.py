import core.contracts.web_services.direct2game.requests as fnt
from frontends.gamespy.library.network.http_data import HttpData

from ..abstractions.contracts import (
    RequestBase,
)


class GetPurchaseHistoryRequest(fnt.GetPurchaseHistoryRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: HttpData) -> "GetPurchaseHistoryRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["game_id"] = data.int_mapping["gameid"]
        data_dict["proof"] = data.str_mapping["proof"]
        data_dict["access_token"] = data.str_mapping.get(
            "access_token", data.str_mapping.get("accesstoken")
        )
        data_dict["certificate"] = data.str_mapping["certificate"]

        data = GetPurchaseHistoryRequest(**data_dict)
        return data


class GetStoreAvailabilityRequest(fnt.GetStoreAvailabilityRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: HttpData) -> "GetStoreAvailabilityRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["game_id"] = data.int_mapping["gameid"]
        data_dict["version"] = data.int_mapping["version"]
        data_dict["region"] = data.str_mapping["region"]
        data_dict["access_token"] = data.str_mapping["accesstoken"]
        data = GetStoreAvailabilityRequest(**data_dict)
        return data
