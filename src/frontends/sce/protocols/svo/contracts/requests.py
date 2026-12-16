from pydantic import BaseModel

import core.contracts.sce.svo_requests as fnt

from ..abstractions.contracts import RequestBase


class SVORequest(fnt.SVORequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "SVORequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = SVORequest(**data_dict)
        return data
