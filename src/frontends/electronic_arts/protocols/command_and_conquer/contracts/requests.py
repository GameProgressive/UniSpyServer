from pydantic import BaseModel

import core.contracts.electronic_arts.command_and_conquer_requests as fnt

from ..abstractions.contracts import RequestBase


class CNCOnlineRequest(fnt.CNCOnlineRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "CNCOnlineRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = CNCOnlineRequest(**data_dict)
        return data
