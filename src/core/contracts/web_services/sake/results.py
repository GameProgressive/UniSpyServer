from pydantic import field_validator

from core.contracts.web_services.sake.base import (
    ResultBase,
)


class CreateRecordResult(ResultBase):
    table_id: str
    record_id: int
    # fields: dict


class UpdateRecordResult(ResultBase):
    table_id: str
    record_id: int


class GetMyRecordsResult(ResultBase):
    records: list[dict]
    fields: list[str]

    @field_validator("records", mode="before")
    @classmethod
    def accept_legacy_record(cls, value: object) -> object:
        if isinstance(value, dict):
            return [value] if value else []
        return value


class SearchForRecordsResult(ResultBase):
    records_list: list[dict]
    fields: list[str]


class GetSpecificRecordsResult(ResultBase):
    records: dict


class GetRandomRecordsResult(ResultBase):
    records: dict


class GetRecordLimitResult(ResultBase):
    pass


class GetRecordCountResult(ResultBase):
    count: int


class RateRecordResult(ResultBase):
    pass


class DeleteRecordResult(ResultBase):
    pass
