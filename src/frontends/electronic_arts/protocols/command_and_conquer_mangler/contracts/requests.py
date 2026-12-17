from pydantic import BaseModel

import core.contracts.electronic_arts.command_and_conquer_mangler_requests as fnt

from ..abstractions.contracts import RequestBase


class CNCManglerRequest(fnt.CNCManglerRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "CNCManglerRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = CNCManglerRequest(**data_dict)
        return data
