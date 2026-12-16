from pydantic import BaseModel

import core.contracts.gamespy.arcade_requests as fnt

from ..abstractions.contracts import RequestBase


class ArcadeRequest(fnt.ArcadeRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "ArcadeRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = ArcadeRequest(**data_dict)
        return data
