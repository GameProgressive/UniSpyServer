from xml.etree import ElementTree as ET

from pydantic import BaseModel

import core.contracts.gamespy.brigades_requests as fnt
from core.contracts.gateway import Request
from frontends.library.transport.soap import repeated
from frontends.library.transport.xml import capture_packet, credentials, operation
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


_INPUT_NAMES = {
    "GameID": "game_id",
    "BrigadeID": "brigade_id",
    "CreatorProfileID": "creator_profile_id",
    "LeaderProfileID": "leader_profile_id",
    "RecruitingType": "recruiting_type",
    "Name": "name",
    "Tag": "tag",
    "Url": "url",
    "MotD": "motd",
    "RoleID": "role_id",
    "RoleName": "role_name",
    "IsDefault": "is_default",
    "FileID": "file_id",
    "BrigadeHistoryEntryType": "brigade_history_entry_type",
    "BrigadeMemberID": "brigade_member_id",
    "BrigadeRecruitingType": "brigade_recruiting_type",
    "EntitlementID": "entitlement_id",
    "MatchID": "match_id",
    "MaxResults": "max_results",
    "OnBrigade": "on_brigade",
    "Statuses": "statuses",
    "TargetProfileID": "target_profile_id",
    "ToProfileID": "to_profile_id",
    "Action": "action",
    "CustomTitle": "custom_title",
    "DateCreated": "date_created",
    "Message": "message",
    "SearchPattern": "search_pattern",
    "Brigade": "brigade",
    "Role": "role",
    "EntitlementIDs": "entitlement_ids",
    "ExtraParams": "extra_params",
}


def _normalize(fields, model):
    normalized = {}
    for key, value in fields.items():
        name = _INPUT_NAMES.get(key)
        if name not in model.model_fields:
            continue
        if key in ("Role", "Brigade"):
            if not isinstance(value, dict):
                raise ValueError("Expected a record")
            value = _normalize(value, fnt.Role if key == "Role" else fnt.Brigade)
        elif key == "EntitlementIDs":
            value = [_identifier(item) for item in value]
        elif key == "DateCreated":
            from datetime import datetime

            if not isinstance(value, str):
                raise ValueError
            if not value.strip():
                continue
            created = datetime.fromisoformat(value.strip())
            if created.tzinfo is None:
                raise ValueError
            value = created.timestamp()
        elif key == "IsDefault":
            flag = str(value).strip().lower()
            if flag not in ("0", "1", "true", "false"):
                raise ValueError("Invalid role flag")
            value = flag in ("1", "true")
        elif key.endswith("ID") or key in {
            "BrigadeHistoryEntryType",
            "BrigadeRecruitingType",
            "MaxResults",
            "OnBrigade",
            "Statuses",
            "RecruitingType",
        }:
            value = _identifier(value)
        elif isinstance(value, str):
            value = value.strip()
        normalized[name] = value
    return normalized


class BrigadesRequest(fnt.BrigadesRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "BrigadesRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        command = fnt.BrigadesCommand()
        if not data_dict["path"].startswith("/internal/"):
            packet = Request.model_validate(
                {key: value for key, value in data_dict.items() if key in Request.model_fields}
            )
            snapshot = capture_packet(packet)
            if data_dict["method"] == "POST":
                try:
                    decoded = operation(
                        packet.body,
                        allow_body=True,
                        limit=512 * 1024,
                    )
                except (ET.ParseError, ValueError):
                    command = fnt.BrigadesCommand(malformed=True)
                else:
                    if snapshot is not None:
                        snapshot.command_name = decoded.command_name
                        snapshot.request_dict = decoded.model_copy(deep=True).request_dict
                    try:
                        values = credentials(
                            decoded, "Request", "LoginCertificate", "Proof", "GameID"
                        )
                        authenticate(values)
                        fields = values.pop("request_dict")
                        for key in ("EntitlementIDs", "ExtraParams"):
                            if key in fields:
                                fields[key] = repeated(fields, key)
                        fields = _normalize(fields, fnt.BrigadeFields)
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
            if snapshot is not None:
                data_dict["debug_request"] = snapshot
            data_dict["session_token"] = next(
                (v for k, v in packet.headers.items() if k.lower() == "sessiontoken"), ""
            )
            for key in ("headers", "query", "body"):
                data_dict.pop(key, None)
        data_dict.update(dict(command))
        data = BrigadesRequest(**data_dict)
        return data
