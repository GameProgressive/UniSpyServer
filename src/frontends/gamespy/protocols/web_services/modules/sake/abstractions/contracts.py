from frontends.gamespy.library.gp_tickets import is_ticket
from frontends.gamespy.library.title_keys import TITLE_KEYS, TITLE_NAMES
import core.contracts.web_services.sake.base as shared
from core.contracts.web_services.sake.base import NAMESPACE as NAMESPACE
from core.contracts.web_services.sake.base import ResultBase as ResultBase
from frontends.gamespy.library.network.http_data import HttpData
from frontends.gamespy.protocols.web_services.abstractions import contracts as lib

from ..aggregates.enums import (
    CommandName,
    SakeCode,
    SakePlatform,
)
from ..aggregates.exceptions import (
    SakeException,
)
from ..aggregates.utils import (
    RecordConverter,
)


class RequestBase(shared.RequestBase, lib.RequestBase):
    @property
    def secret_key(self) -> str | None:
        return self.str_mapping.get("secretKey")

    def verify_title(self) -> None:
        if self.str_mapping.get("loginTicket") and (
            not self.secret_key
            or TITLE_KEYS.get(TITLE_NAMES.get(self.game_id, "")) != self.secret_key
        ):
            raise SakeException(SakeCode.SECRET_KEY_INVALID.value, self.command_name)

    @staticmethod
    def gs_parse(raw_request: HttpData) -> "RequestBase":
        data = lib.RequestBase.gs_parse(raw_request)
        data_dict = data.parsed_fields()
        data_dict["command_name"] = CommandName(
            "GetRandomRecords"
            if data.command_name == "GetRandomRecord"
            else data.command_name
        )
        data_dict["platform"] = SakePlatform.Windows
        data_dict["game_id"] = data.int_mapping["gameid"]

        data_dict["table_id"] = data.str_mapping["tableid"]
        ticket = data.str_mapping.get("loginTicket")
        tokens = [
            value
            for header, value in (raw_request.headers or {}).items()
            if header.lower() == "sessiontoken"
        ]
        if (
            (ticket and (tokens or not is_ticket(ticket)))
            or len(tokens) > 1
            or not (ticket or tokens)
        ):
            raise SakeException(
                SakeCode.LOGIN_TICKET_INVALID.value, data_dict["command_name"]
            )
        if not ticket:
            data_dict["platform"] = SakePlatform.Unity
        data_dict["login_ticket"] = ticket or tokens[0]
        return RequestBase(**data_dict)

    @staticmethod
    def _get_record_field(request: lib.RequestBase) -> dict:
        command_name = CommandName(request.command_name)
        rf = request.dict_mapping["values"]
        if "RecordField" not in rf:
            raise SakeException(SakeCode.FIELD_NOT_FOUND.value, command_name)
        values = rf["RecordField"]
        if (
            isinstance(values, dict)
            and len(values) == 2
            and "name" in values
            and "value" in values
        ):
            values = [values]
        if not isinstance(values, list):
            raise SakeException(SakeCode.FIELD_TYPE_INVALID.value, command_name)
        s_value = RecordConverter.to_searchable_format(values)
        return s_value


class ResponseBase(lib.ResponseBase):
    _result: ResultBase

    def __init__(self, result: ResultBase) -> None:
        super().__init__(result)

    def build(self) -> None:
        """
        in c# sdk session token is like login ticket
        """
        body = str(self._content)
        headers = {
            "Content-Type": "text/xml; charset=utf-8",
            "SessionToken": self._result.login_ticket,
            "Content-Length": len(body.encode()),
        }
        self.sending_buffer = HttpData(path=None, body=body, headers=headers)
