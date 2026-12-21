import math
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from .base import RequestBase
from .enums import SakeRecordType


class Condition(BaseModel):
    name: str
    op: Literal["=", "!=", ">", "<", ">=", "<="]
    text: str | None = None
    number: Decimal | None = None


class Order(BaseModel):
    name: str
    descending: bool = False


_INTEGER_BOUNDS = {
    SakeRecordType.BYTE: (0, 255),
    SakeRecordType.SHORT: (-(2**15), 2**15 - 1),
    SakeRecordType.INT: (-(2**31), 2**31 - 1),
    SakeRecordType.INT64: (-(2**63), 2**63 - 1),
}


class CreateRecordRequest(RequestBase):
    records: dict[str, dict] = Field(min_length=1, max_length=256)

    @field_validator("records")
    @classmethod
    def validate_records(cls, records: dict[str, dict]) -> dict[str, dict]:
        for field in records.values():
            if set(field) != {"type", "value"}:
                raise ValueError("Expected a typed SAKE value")
            kind = SakeRecordType(field["type"])
            value = field["value"]
            if kind in _INTEGER_BOUNDS:
                low, high = _INTEGER_BOUNDS[kind]
                number = value
                valid = type(number) is int and low <= number <= high
            elif kind == SakeRecordType.FLOAT:
                valid = (
                    type(value) in (int, float)
                    and abs(value) <= 3.4028235e38
                    and math.isfinite(value)
                )
            elif kind == SakeRecordType.BOOL:
                valid = isinstance(value, bool)
            else:
                valid = isinstance(value, str) and "\0" not in value
            if not valid:
                raise ValueError(f"Invalid {kind.value}")
        return records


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


class GetSpecificRecordsRequest(RequestBase):
    # Retain the XML element names used by older frontend clients.
    record_ids: dict[str, list[str]]
    fields: dict[str, list[str]]

    @field_validator("record_ids")
    @classmethod
    def validate_ids(cls, values: dict[str, list[str]]) -> dict[str, list[str]]:
        ids = values.get("int", [])
        if not 1 <= len(ids) <= 1024 or any(not 0 < int(i) <= 2147483647 for i in ids):
            raise ValueError("Invalid record IDs")
        return values

    @field_validator("fields")
    @classmethod
    def validate_fields(cls, values: dict[str, list[str]]) -> dict[str, list[str]]:
        if not 1 <= len(values.get("string", [])) <= 256:
            raise ValueError("Invalid field list")
        return values


class RateRecordRequest(RequestBase):
    record_id: str = Field(pattern=r"^[0-9]{1,10}$")
    rating: str = Field(pattern=r"^[0-9]{1,3}$")

    @field_validator("rating")
    @classmethod
    def validate_rating(cls, rating: str) -> str:
        if int(rating) > 255:
            raise ValueError("Rating must be a byte")
        return rating


class SearchForRecordsRequest(GetMyRecordsRequest):
    conditions: list[Condition] = Field(default_factory=list, max_length=512)
    offset: str = Field(pattern=r"^-?[0-9]{1,10}$")
    max_value: int
    surrounding: str | None
    cache_flag: str | None
    owner_ids: list[int] | None = Field(max_length=1024)
    sort: list[Order] = Field(default_factory=list, max_length=256)


class UpdateRecordRequest(CreateRecordRequest):
    record_id: str = Field(pattern=r"^[0-9]{1,10}$")


class GetRecordCountRequest(RequestBase):
    conditions: list[Condition] = Field(default_factory=list, max_length=512)
    pass
