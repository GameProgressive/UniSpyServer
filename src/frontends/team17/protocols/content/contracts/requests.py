from pydantic import BaseModel

import core.contracts.team17.content_requests as fnt

from ..abstractions.contracts import RequestBase


class Team17Request(fnt.Team17Request, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "Team17Request":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = Team17Request(**data_dict)
        return data
