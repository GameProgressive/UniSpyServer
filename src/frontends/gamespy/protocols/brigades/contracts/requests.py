from xml.etree import ElementTree as ET

from pydantic import BaseModel

import core.contracts.gamespy.brigades_requests as fnt
from core.contracts.gateway import Request
from frontends.library.transport.soap import repeated
from frontends.library.transport.xml import credentials, operation
from frontends.verification.certificate import authenticate

from ..abstractions.contracts import RequestBase


def _identifier(value: object) -> int:
    if isinstance(value, str):
        raw = value.strip()
        if not raw.isascii() or not raw.isdigit() or len(raw) > 10:
            raise ValueError("Invalid unsigned integer")
        return int(raw)
    if type(value) is not int:
        raise ValueError("Invalid identifier")
    return value


def _normalize(fields, model):
    for spec in model.model_fields.values():
        key = spec.alias
        if key not in fields:
            continue
        value = fields[key]
        if key in ("Role", "Brigade") and isinstance(value, dict):
            _normalize(value, fnt.Role if key == "Role" else fnt.Brigade)
        elif key == "EntitlementIDs":
            fields[key] = [_identifier(item) for item in value]
        elif key == "DateCreated":
            from datetime import datetime

            if not isinstance(value, str):
                raise ValueError
            if not value.strip():
                fields.pop(key)
            else:
                created = datetime.fromisoformat(value.strip())
                if created.tzinfo is None:
                    raise ValueError
                fields[key] = created.timestamp()
        elif key.endswith("ID") or key in {
            "BrigadeHistoryEntryType",
            "BrigadeRecruitingType",
            "MaxResults",
            "OnBrigade",
            "Statuses",
            "RecruitingType",
        }:
            fields[key] = _identifier(value)
        elif isinstance(value, str):
            fields[key] = value.strip()


class BrigadesRequest(fnt.BrigadesRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "BrigadesRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        command = fnt.BrigadesCommand()
        if not data_dict["path"].startswith("/internal/"):
            data_dict["query"] = ""
            if data_dict["method"] == "POST":
                try:
                    decoded = operation(
                        Request.model_validate(
                            {
                                k: v
                                for k, v in data_dict.items()
                                if k in Request.model_fields
                            }
                        ).body,
                        allow_body=True,
                        limit=512 * 1024,
                    )
                except (ET.ParseError, ValueError):
                    command = fnt.BrigadesCommand(malformed=True)
                else:
                    try:
                        values = credentials(
                            decoded, "Request", "LoginCertificate", "Proof", "GameID"
                        )
                        authenticate(values)
                        fields = values.pop("request_dict")
                        for key in ("EntitlementIDs", "ExtraParams"):
                            if key in fields:
                                fields[key] = repeated(fields, key)
                        _normalize(fields, fnt.BrigadeFields)
                        values["fields"] = fnt.BrigadeFields.model_validate(fields)
                        command = fnt.BrigadesCommand(**values)
                    except ValueError:
                        command = fnt.BrigadesCommand(
                            command_name=decoded.command_name, malformed=True
                        )
            from .wire import ACTIONS

            header = (
                next(
                    (
                        v
                        for k, v in data_dict.get("headers", {}).items()
                        if k.lower() == "soapaction"
                    ),
                    "",
                )
                .strip()
                .strip('"')
                .split("/")[-1]
            )
            if command.command_name not in ACTIONS or (
                header and header != command.command_name
            ):
                command = fnt.BrigadesCommand(malformed=True)
            data_dict["body"] = b""
        data_dict.update(dict(command))
        data = BrigadesRequest(**data_dict)
        return data
