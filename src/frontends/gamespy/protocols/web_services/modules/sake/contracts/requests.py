import re
from decimal import Decimal

import core.contracts.web_services.sake.requests as fnt
from core.contracts.web_services.sake.enums import SakeCode
from frontends.gamespy.library.abstractions.contracts import HttpData

from ..abstractions.contracts import (
    RequestBase,
)
from ..aggregates.exceptions import SakeException


def _conditions(req):
    result = []
    condition = req.str_mapping.get("filter")
    if not condition:
        return []
    if not isinstance(condition, str) or len(condition) > 4096:
        raise SakeException(SakeCode.FILTER_INVALID.value, req.command_name)
    for clause in re.split(r"(?i)\s+AND\s+", condition.strip()):
        match = re.fullmatch(
            r"([A-Za-z_][A-Za-z_0-9]*)\s*(>=|<=|!=|=|>|<)\s*(-?\d+(?:\.\d+)?|'[^']*')",
            clause,
        )
        if not match:
            raise SakeException(SakeCode.FILTER_INVALID.value, req.command_name)
        name, op, literal = match.groups()
        if literal.startswith("'"):
            result.append(fnt.Condition(name=name, op=op, text=literal[1:-1]))
        else:
            result.append(fnt.Condition(name=name, op=op, number=Decimal(literal)))
    return result


def _order(req):
    expression = req.str_mapping.get("sort")
    result = []
    if expression:
        for term in expression.split(","):
            match = re.fullmatch(
                r"([A-Za-z_][A-Za-z_0-9]*)(?:\s+(asc|desc))?",
                term.strip(),
                re.IGNORECASE,
            )
            if not match:
                raise SakeException(SakeCode.SORT_INVALID.value, req.command_name)
            name, direction = match.groups()
            result.append(
                fnt.Order(name=name, descending=(direction or "").lower() == "desc")
            )
    return result


def _items(value):
    return value if isinstance(value, list) else [value]


class CreateRecordRequest(fnt.CreateRecordRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: HttpData) -> "CreateRecordRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["records"] = RequestBase._get_record_field(data)
        import base64

        from core.contracts.web_services.sake.enums import SakeRecordType

        for field in data_dict["records"].values():
            kind = SakeRecordType(field["type"])
            if kind == SakeRecordType.BINARY:
                base64.b64decode(field["value"], validate=True)
            if kind == SakeRecordType.BYTE and isinstance(field["value"], str):
                field["value"] = int(field["value"])
        data = CreateRecordRequest(**data_dict)
        return data


class DeleteRecordRequest(fnt.DeleteRecordRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: HttpData) -> "DeleteRecordRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["record_id"] = data.int_mapping["recordid"]
        data = DeleteRecordRequest(**data_dict)
        return data


class GetMyRecordsRequest(fnt.GetMyRecordsRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: HttpData) -> "GetMyRecordsRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        fields = data.dict_mapping["fields"]["string"]
        data_dict["fields"] = fields if isinstance(fields, list) else [fields]
        data = GetMyRecordsRequest(**data_dict)
        return data


class GetRandomRecordsRequest(fnt.GetRandomRecordsRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: HttpData) -> "GetRandomRecordsRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["max_value"] = data.int_mapping.get("max", 1)
        fields = data.dict_mapping["fields"]["string"]
        data_dict["fields"] = fields if isinstance(fields, list) else [fields]
        data_dict["conditions"] = _conditions(data)
        for key in ("filter", "sort"):
            data_dict["request_dict"].pop(key, None)
        data = GetRandomRecordsRequest(**data_dict)
        return data


class GetRecordLimitRequest(fnt.GetRecordLimitRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: HttpData) -> "GetRecordLimitRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data = GetRecordLimitRequest(**data_dict)
        return data


class GetSpecificRecordsRequest(fnt.GetSpecificRecordsRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: HttpData) -> "GetSpecificRecordsRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["record_ids"] = {"int": _items(data.dict_mapping["recordids"]["int"])}
        data_dict["fields"] = {"string": _items(data.dict_mapping["fields"]["string"])}
        data = GetSpecificRecordsRequest(**data_dict)
        return data


class RateRecordRequest(fnt.RateRecordRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: HttpData) -> "RateRecordRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["record_id"] = data.str_mapping["recordid"]
        data_dict["rating"] = data.str_mapping["rating"]

        data = RateRecordRequest(**data_dict)
        return data


class SearchForRecordsRequest(fnt.SearchForRecordsRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: HttpData) -> "SearchForRecordsRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["offset"] = data.str_mapping["offset"]
        data_dict["max_value"] = data.int_mapping["max"]
        fields = data.dict_mapping["fields"]
        names = fields["string"]
        data_dict["fields"] = names if isinstance(names, list) else [names]
        data_dict["surrounding"] = data.str_mapping.get("surrounding")
        data_dict["sort"] = _order(data)

        owners = data.request_dict.get("ownerids")
        if isinstance(owners, dict):
            owners = owners.get("int")
        data_dict["owner_ids"] = _items(owners) if owners else None

        data_dict["cache_flag"] = data.str_mapping.get("cacheFlag")

        data_dict["conditions"] = _conditions(data)
        for key in ("filter", "sort"):
            data_dict["request_dict"].pop(key, None)
        data = SearchForRecordsRequest(**data_dict)
        return data


class UpdateRecordRequest(fnt.UpdateRecordRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: HttpData) -> "UpdateRecordRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["record_id"] = data.str_mapping["recordid"]
        data_dict["records"] = RequestBase._get_record_field(data)
        data = UpdateRecordRequest(**data_dict)
        return data


class GetRecordCountRequest(fnt.GetRecordCountRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: HttpData) -> "GetRecordCountRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["conditions"] = _conditions(data)
        for key in ("filter", "sort"):
            data_dict["request_dict"].pop(key, None)
        data = GetRecordCountRequest(**data_dict)
        return data
