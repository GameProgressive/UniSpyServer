from .base import (
    ResultBase,
)
from .requests import RecordField


class CreateRecordResult(ResultBase):
    table_id: str
    record_id: int
    # fields: dict


class UpdateRecordResult(ResultBase):
    table_id: str
    record_id: int


class GetMyRecordsResult(ResultBase):
    records: list[dict[str, RecordField | int | float]]
    fields: list[str]


class SearchForRecordsResult(ResultBase):
    records_list: list[dict[str, RecordField | int | float]]
    fields: list[str]


class GetSpecificRecordsResult(GetMyRecordsResult):
    pass


class GetRandomRecordsResult(GetMyRecordsResult):
    pass


class GetRecordLimitResult(ResultBase):
    limit_per_owner: int
    num_owned: int


class GetRecordCountResult(ResultBase):
    count: int


class RateRecordResult(ResultBase):
    num_ratings: int
    average_rating: float


class DeleteRecordResult(ResultBase):
    pass
