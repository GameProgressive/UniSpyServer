from core.contracts.web_services.base import RequestBase
from core.contracts.web_services.sake.base import (
    RequestBase,
)


class CreateRecordRequest(RequestBase):
    records: dict
    """
    (name,type,value)
    """


class DeleteRecordRequest(RequestBase):
    record_id: int


class GetMyRecordsRequest(RequestBase):
    fields: list


class GetRandomRecordsRequest(RequestBase):
    max_value: int
    fields: list


class GetRecordLimitRequest(RequestBase):
    pass


class GetSpecificRecordsRequest(RequestBase):
    record_ids: dict
    """
    [
    (field_name,field_type),
    (field_name,field_type),
    (field_name,field_type),
    ...
    (field_name,field_type)
    ]
    """
    fields: dict
    """
    [
    (field_name,field_type),
    (field_name,field_type),
    (field_name,field_type),
    ...
    (field_name,field_type)
    ]
    """


class RateRecordRequest(RequestBase):
    record_id: str
    rating: str


class SearchForRecordsRequest(RequestBase):
    offset: str
    max_value: int
    surrounding: str | None
    cache_flag: str | None
    fields: list[str]
    """
    [
    (field_name, field_type),
    (field_name, field_type),
    (field_name, field_type),
    ...
    (field_name, field_type)
    ]
    """
    owner_ids: list | None
    sort: str | None
    filter: str | None


class UpdateRecordRequest(RequestBase):
    record_id: str
    records: dict
    """
    [
    (field_name,field_type,field_value),
    (field_name,field_type,field_value),
    (field_name,field_type,field_value),
    ...
    (field_name,field_type,field_value)
    ]
    """


class GetRecordCountRequest(RequestBase):
    pass
