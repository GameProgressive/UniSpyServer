from pydantic import BaseModel

import core.contracts.nintendo_wifi_connection.game_stats_2_requests as fnt

from ..abstractions.contracts import RequestBase


class GameStats2Request(fnt.GameStats2Request, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "GameStats2Request":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = GameStats2Request(**data_dict)
        return data
