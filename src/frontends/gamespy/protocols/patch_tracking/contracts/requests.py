from pydantic import BaseModel

import core.contracts.gamespy.patch_tracking_requests as fnt

from ..abstractions.contracts import RequestBase


class PTRequest(fnt.PTRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "PTRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = PTRequest(**data_dict)
        return data
