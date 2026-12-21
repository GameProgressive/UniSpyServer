from pydantic import BaseModel

import core.contracts.team17.content_requests as fnt

from ..abstractions.contracts import RequestBase


class Team17Request(fnt.Team17Request, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "Team17Request":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        from .wire import normalize_host, normalize_path

        data_dict.update(
            host=normalize_host(data_dict["headers"]["host"]),
            resource=normalize_path(data_dict["path"]),
            metadata_only=data_dict["method"] == "HEAD",
        )
        data = Team17Request(**data_dict)
        return data
