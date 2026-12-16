from pydantic import BaseModel

import core.contracts.sce.dnas_requests as fnt

from ..abstractions.contracts import RequestBase


class DNASRequest(fnt.DNASRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "DNASRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = DNASRequest(**data_dict)
        return data
