from frontends.gamespy.protocols.web_services.aggregates.soap_envelop import (
    SoapEnvelop,
)

from ..abstractions.contracts import (
    ResponseBase,
)
from ..aggregates.enums import (
    CommandName,
    SakeCode,
)
from ..aggregates.exceptions import SakeException
from ..aggregates.utils import (
    RecordConverter,
)
from .results import (
    CreateRecordResult,
    DeleteRecordResult,
    GetMyRecordsResult,
    GetRandomRecordsResult,
    GetRecordCountResult,
    GetRecordLimitResult,
    GetSpecificRecordsResult,
    RateRecordResult,
    SearchForRecordsResult,
    UpdateRecordResult,
)


class CreateRecordResponse(ResponseBase):
    _result: CreateRecordResult

    def __init__(self, result: CreateRecordResult) -> None:
        assert isinstance(result, CreateRecordResult)
        super().__init__(result)

    def build(self) -> None:
        self._content = SoapEnvelop("CreateRecordResponse")
        self._content.add("CreateRecordResult", SakeCode.SUCCESS.value)
        self._content.add("recordid", self._result.record_id)
        super().build()


class UpdateRecordResponse(ResponseBase):
    _result: UpdateRecordResult

    def __init__(self, result: UpdateRecordResult) -> None:
        assert isinstance(result, UpdateRecordResult)
        super().__init__(result)

    def build(self) -> None:
        self._content = SoapEnvelop("UpdateRecordResponse")
        self._content.add("UpdateRecordResult", SakeCode.SUCCESS.value)
        self._content.add("recordid", self._result.record_id)
        super().build()


class DeleteRecordResponse(ResponseBase):
    _result: DeleteRecordResult

    def __init__(self, result: DeleteRecordResult) -> None:
        assert isinstance(result, DeleteRecordResult)
        super().__init__(result)

    def build(self) -> None:
        self._content = SoapEnvelop("DeleteRecordResponse")
        self._content.add("DeleteRecordResult", SakeCode.SUCCESS.value)
        super().build()


def _records(command: str, rows: list[dict], fields: list[str]) -> SoapEnvelop:
    remaining = 32 * 1024**2
    for row in rows:
        remaining -= sum(
            128
            + 6
            * len(
                str(
                    row[key]["value"] if isinstance(row[key], dict) else row[key]
                ).encode()
            )
            for key in fields
        )
        if remaining < 0:
            raise SakeException(
                SakeCode.DATABASE_UNAVAILABLE.value, CommandName(command)
            )
    content = SoapEnvelop(f"{command}Response")
    content.add(f"{command}Result", SakeCode.SUCCESS.value)
    content.add("values")
    content.add(
        "ArrayOfRecordValue",
        [
            {"RecordValue": [RecordConverter.wire_value(row[name]) for name in fields]}
            for row in rows
        ],
    )
    return content


class GetMyRecordsResponse(ResponseBase):
    _result: GetMyRecordsResult

    def __init__(self, result: GetMyRecordsResult) -> None:
        assert isinstance(result, GetMyRecordsResult)
        super().__init__(result)

    def build(self) -> None:
        self._content = _records(
            self._result.command_name.value, self._result.records, self._result.fields
        )
        super().build()


class GetSpecificRecordsResponse(GetMyRecordsResponse):
    _result: GetSpecificRecordsResult

    def __init__(self, result: GetSpecificRecordsResult) -> None:
        assert isinstance(result, GetSpecificRecordsResult)
        super().__init__(result)


class GetRandomRecordsResponse(GetMyRecordsResponse):
    _result: GetRandomRecordsResult

    def __init__(self, result: GetRandomRecordsResult) -> None:
        assert isinstance(result, GetRandomRecordsResult)
        super().__init__(result)


class SearchForRecordsResponse(ResponseBase):
    _result: SearchForRecordsResult

    def __init__(self, result: SearchForRecordsResult) -> None:
        assert isinstance(result, SearchForRecordsResult)
        super().__init__(result)

    def build(self) -> None:
        self._content = _records(
            self._result.command_name.value,
            self._result.records_list,
            self._result.fields,
        )
        super().build()


class GetRecordLimitResponse(ResponseBase):
    _result: GetRecordLimitResult

    def __init__(self, result: GetRecordLimitResult) -> None:
        assert isinstance(result, GetRecordLimitResult)
        super().__init__(result)

    def build(self) -> None:
        self._content = SoapEnvelop("GetRecordLimitResponse")
        self._content.add("GetRecordLimitResult", SakeCode.SUCCESS.value)
        self._content.add("limitPerOwner", self._result.limit_per_owner)
        self._content.add("numOwned", self._result.num_owned)
        super().build()


class RateRecordResponse(ResponseBase):
    _result: RateRecordResult

    def __init__(self, result: RateRecordResult) -> None:
        assert isinstance(result, RateRecordResult)
        super().__init__(result)

    def build(self) -> None:
        self._content = SoapEnvelop("RateRecordResponse")
        self._content.add("RateRecordResult", SakeCode.SUCCESS.value)
        self._content.add("numRatings", self._result.num_ratings)
        self._content.add("averageRating", self._result.average_rating)
        super().build()


class GetRecordCountResponse(ResponseBase):
    _result: GetRecordCountResult

    def __init__(self, result: GetRecordCountResult) -> None:
        assert isinstance(result, GetRecordCountResult)
        super().__init__(result)

    def build(self) -> None:
        self._content = SoapEnvelop("GetRecordCountResponse")
        self._content.add("GetRecordCountResult", "Success")
        self._content.add("count", self._result.count)
        super().build()
