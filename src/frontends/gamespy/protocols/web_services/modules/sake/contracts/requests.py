import core.contracts.web_services.sake.requests as fnt
from frontends.gamespy.library.abstractions.contracts import HttpData

from ..abstractions.contracts import (
    RequestBase,
)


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
        data_dict["sort"] = data.str_mapping.get("sort")

        owners = data.request_dict.get("ownerids")
        if isinstance(owners, dict):
            owners = owners.get("int")
        data_dict["owner_ids"] = _items(owners) if owners else None

        data_dict["cache_flag"] = data.str_mapping.get("cacheFlag")

        data_dict["filter"] = data.str_mapping.get("filter")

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
        data = GetRecordCountRequest(**data_dict)
        return data
