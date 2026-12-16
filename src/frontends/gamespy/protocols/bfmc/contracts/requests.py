from pydantic import BaseModel

import core.contracts.gamespy.bfmc_requests as fnt

from ..abstractions.contracts import RequestBase


class BFMCRequest(fnt.BFMCRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "BFMCRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = BFMCRequest(**data_dict)
        return data
