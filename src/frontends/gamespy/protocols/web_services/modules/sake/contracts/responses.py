from frontends.gamespy.protocols.web_services.aggregations.soap_envelop import (
    SoapEnvelop,
)
from frontends.gamespy.protocols.web_services.modules.sake.abstractions.contracts import (
    ResponseBase,
)
from frontends.gamespy.protocols.web_services.modules.sake.aggregates.enums import (
    SakeCode,
)
from frontends.gamespy.protocols.web_services.modules.sake.aggregates.utils import (
    RecordConverter,
)
from frontends.gamespy.protocols.web_services.modules.sake.contracts.results import (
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

    def build(self) -> None:
        self._content = SoapEnvelop("CreateRecordResponse")
        self._content.add("CreateRecordResult", SakeCode.SUCCESS.value)
        self._content.add("recordid", self._result.record_id)
        super().build()


class UpdateRecordResponse(ResponseBase):
    _result: UpdateRecordResult

    def build(self) -> None:
        self._content = SoapEnvelop("UpdateRecordResponse")
        self._content.add("UpdateRecordResult", SakeCode.SUCCESS.value)
        self._content.add("recordid", self._result.record_id)
        super().build()


class DeleteRecordResponse(ResponseBase):
    _result: DeleteRecordResult

    def build(self) -> None:
        self._content = SoapEnvelop("DeleteRecordResponse")
        self._content.add("DeleteRecordResult", SakeCode.SUCCESS.value)
        super().build()


def _records(command: str, rows: list[dict], fields: list[str]) -> SoapEnvelop:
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

    def build(self) -> None:
        self._content = _records(
            self._result.command_name.value, self._result.records, self._result.fields
        )
        super().build()


class GetSpecificRecordsResponse(GetMyRecordsResponse):
    _result: GetSpecificRecordsResult


class GetRandomRecordsResponse(GetMyRecordsResponse):
    _result: GetRandomRecordsResult


class SearchForRecordsResponse(ResponseBase):
    _result: SearchForRecordsResult

    def build(self) -> None:
        self._content = _records(
            self._result.command_name.value,
            self._result.records_list,
            self._result.fields,
        )
        super().build()


class GetRecordLimitResponse(ResponseBase):
    _result: GetRecordLimitResult

    def build(self) -> None:
        self._content = SoapEnvelop("GetRecordLimitResponse")
        self._content.add("GetRecordLimitResult", SakeCode.SUCCESS.value)
        self._content.add("limitPerOwner", self._result.limit_per_owner)
        self._content.add("numOwned", self._result.num_owned)
        super().build()


class RateRecordResponse(ResponseBase):
    _result: RateRecordResult

    def build(self) -> None:
        self._content = SoapEnvelop("RateRecordResponse")
        self._content.add("RateRecordResult", SakeCode.SUCCESS.value)
        self._content.add("numRatings", self._result.num_ratings)
        self._content.add("averageRating", self._result.average_rating)
        super().build()


class GetRecordCountResponse(ResponseBase):
    _result: GetRecordCountResult

    def build(self) -> None:
        self._content = SoapEnvelop("GetRecordCountResponse")
        self._content.add("GetRecordCountResult", "Success")
        self._content.add("count", self._result.count)
        super().build()
