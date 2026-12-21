from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field
from typing_extensions import TypedDict

from .base import RequestBase


class RecordField(TypedDict):
    type: Literal[
        "byte",
        "short",
        "int",
        "int64",
        "float",
        "ascii",
        "unicode",
        "bool",
        "date",
        "binary",
    ]
    value: int | float | bool | str


class Condition(BaseModel):
    name: str
    op: Literal["=", "!=", ">", "<", ">=", "<="]
    text: str | None = None
    number: Decimal | None = None


class Order(BaseModel):
    name: str
    descending: bool = False


class CreateRecordRequest(RequestBase):
    records: dict[str, RecordField] = Field(min_length=1, max_length=256)


class DeleteRecordRequest(RequestBase):
    record_id: int = Field(ge=1, le=2147483647)


class GetMyRecordsRequest(RequestBase):
    fields: list[str] = Field(min_length=1, max_length=256)


class GetRandomRecordsRequest(GetMyRecordsRequest):
    conditions: list[Condition] = Field(default_factory=list, max_length=512)
    # The native SDK always requests one, some titles omit max.
    max_value: int = 1


class GetRecordLimitRequest(RequestBase):
    pass


class GetSpecificRecordsRequest(GetMyRecordsRequest):
    record_ids: list[Annotated[int, Field(ge=1, le=2147483647)]] = Field(
        min_length=1, max_length=1024
    )


class RateRecordRequest(RequestBase):
    record_id: int = Field(ge=1, le=2147483647)
    rating: int = Field(ge=0, le=255)


class SearchForRecordsRequest(GetMyRecordsRequest):
    conditions: list[Condition] = Field(default_factory=list, max_length=512)
    offset: int
    max_value: int
    surrounding: str | None
    cache_flag: str | None
    owner_ids: list[int] | None = Field(max_length=1024)
    sort: list[Order] = Field(default_factory=list, max_length=256)


class UpdateRecordRequest(CreateRecordRequest):
    record_id: int = Field(ge=1, le=2147483647)


class GetRecordCountRequest(RequestBase):
    conditions: list[Condition] = Field(default_factory=list, max_length=512)
    pass
