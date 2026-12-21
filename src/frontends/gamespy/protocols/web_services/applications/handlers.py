from frontends.gamespy.protocols.game_status.applications.web import serve_statistics
from frontends.library.transport.local import LocalHandler

from ..abstractions.handler import CmdHandlerBase
from ..contracts.requests import SubmissionRequest
from ..contracts.responses import SubmissionResponse
from ..contracts.results import SubmissionResult
from .sake_files import handle_file


class SubmissionHandler(CmdHandlerBase):
    _result: SubmissionResult
    _response: SubmissionResponse

    _request: SubmissionRequest

    def _data_operate(self):
        if self._request.adapter_action != "update":
            return super()._data_operate()
        self._prepare_data()
        data = self._temp_data["data"]
        # Resolve column types under the existing owner lease before decoding.
        data["adapter_action"] = "describe"
        self._upload_data()
        self._fetch_data()
        reply = self._result.body
        if reply["outcome"] != "ok":
            return
        from frontends.gamespy.protocols.web_services.modules.sake.aggregates.enums import (
            SakeRecordType,
        )
        from frontends.gamespy.protocols.web_services.modules.sake.aggregates.utils import (
            RecordConverter,
        )
        from frontends.gamespy.protocols.web_services.modules.sake.contracts.requests import (
            validate_records,
        )

        schema = reply["values"]
        if not isinstance(schema, dict):
            self._result.body = {"outcome": "denied"}
            return
        try:
            fields = []
            for name, text in self._request._updates.items():
                if name not in schema:
                    self._result.body = {"outcome": "unknown_field"}
                    return
                kind = SakeRecordType[schema[name].upper()]
                fields.append({"name": name, "value": {kind.value: {"value": text}}})
            data["adapter_fields"] = validate_records(
                RecordConverter.to_searchable_format(fields)
            )
            data["adapter_action"] = "update"
        except (ValueError, KeyError, TypeError, OverflowError):
            self._result.body = {"outcome": "denied"}
            return
        self._upload_data()
        self._fetch_data()


class StatisticsHandler(LocalHandler):
    def execute(self, request):
        return serve_statistics(request)


class FileHandler(LocalHandler):
    def execute(self, request):
        return handle_file(request)
