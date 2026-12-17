from pydantic import BaseModel

import core.contracts.activision.tony_hawk_requests as fnt

from ..abstractions.contracts import RequestBase


class TonyHawkRequest(fnt.TonyHawkRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "TonyHawkRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = TonyHawkRequest(**data_dict)
        return data
