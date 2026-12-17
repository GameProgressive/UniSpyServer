from pydantic import BaseModel

import core.contracts.electronic_arts.crysis_2_requests as fnt

from ..abstractions.contracts import RequestBase


class Crysis2Request(fnt.Crysis2Request, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "Crysis2Request":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = Crysis2Request(**data_dict)
        return data
