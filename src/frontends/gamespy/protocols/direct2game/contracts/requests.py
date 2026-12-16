from pydantic import BaseModel

import core.contracts.gamespy.direct2game_requests as fnt

from ..abstractions.contracts import RequestBase


class Direct2GameRequest(fnt.Direct2GameRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "Direct2GameRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = Direct2GameRequest(**data_dict)
        return data
