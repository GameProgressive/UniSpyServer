from pydantic import BaseModel

from frontends.gamespy.protocols.web_services.modules.sake.aggregates.enums import (
    SakeRecordType,
)


class RecordContext(BaseModel):
    name: str
    value: object
    type: SakeRecordType


class RecordConverter:
    @staticmethod
    def to_searchable_format(record: list[dict]) -> dict:
        searchable_kv = {}
        for field in record:
            name = field["name"]
            if not isinstance(name, str) or name in searchable_kv:
                raise ValueError("Invalid or duplicate SAKE field")
            if not isinstance(field["value"], dict):
                raise ValueError("Missing SAKE field value")
            (wire_type,) = field["value"].keys()
            kind = SakeRecordType(wire_type)
            value = field["value"][wire_type]["value"]
            if kind in (SakeRecordType.INT, SakeRecordType.INT64, SakeRecordType.SHORT):
                value = int(value)
            elif kind == SakeRecordType.FLOAT:
                value = float(value)
            elif kind == SakeRecordType.BOOL:
                value = {"1": True, "true": True, "0": False, "false": False}[
                    str(value).lower()
                ]
            elif kind == SakeRecordType.DATE and not value:
                value = "1970-01-01T00:00:00Z"
            elif value is None:
                value = ""
            searchable_kv[name] = {"value": value, "type": wire_type}
        return searchable_kv

    @staticmethod
    def wire_value(field: dict) -> dict:
        value = field["value"]
        text = str(value).lower() if isinstance(value, bool) else str(value)
        return {field["type"]: {"value": text}}

    @staticmethod
    def to_gamespy_format(searchable_kv: dict) -> list[dict]:
        return [
            {"name": name, "value": RecordConverter.wire_value(field)}
            for name, field in searchable_kv.items()
        ]
