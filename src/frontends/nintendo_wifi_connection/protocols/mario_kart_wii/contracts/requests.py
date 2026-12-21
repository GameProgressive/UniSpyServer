from xml.etree import ElementTree as ET

from pydantic import BaseModel

import core.contracts.nintendo_wifi_connection.mario_kart_wii_requests as fnt
from core.contracts.nintendo_wifi_connection.http import Request
from frontends.library.transport.soap import (
    SoapCommand,
    object_field,
    repeated,
    scalar,
    uint,
)
from frontends.library.transport.xml import operation

from ..abstractions.contracts import RequestBase


class MKWRaceRequest(fnt.MKWRaceRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "MKWRaceRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        command = fnt.RaceCommand()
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
                        actions=ACTIONS,
                    )
                except (ET.ParseError, ValueError):
                    command = fnt.RaceCommand(malformed=True)
                else:
                    try:
                        command = parse_fields(decoded)
                    except ValueError:
                        command = fnt.RaceCommand(
                            command_name=decoded.command_name, invalid_fields=True
                        )
            header = (
                data_dict.get("headers", {})
                .get("soapaction", "")
                .strip()
                .strip('"')
                .rsplit("/", 1)[-1]
            )
            if (
                header in ACTIONS
                and header != command.command_name
                and not command.malformed
            ):
                command = fnt.RaceCommand(
                    command_name=command.command_name, malformed=True
                )
            data_dict["body"] = b""
        data_dict.update(dict(command))
        data = MKWRaceRequest(**data_dict)
        from frontends.nintendo_wifi_connection.library.publication import prepare

        prepare(data)
        return data


RANKINGS = {"GetTopTenRankings", "GetTenAboveRankings", "GetFriendRankings"}
ACTIONS = RANKINGS | {
    "GetRegionalData",
    "GetContestData",
    "SubmitScores",
    "SubmitGhost",
}


def parse_fields(decoded: SoapCommand) -> fnt.RaceCommand:
    import base64

    from frontends.nintendo_wifi_connection.library.mii import validate_mii

    action = decoded.command_name
    data = decoded.request_dict
    if action == "SubmitScores" and "gameData" in data:
        data = object_field(data, "gameData")
    fields: dict[str, object] = {
        "command_name": action,
        "game_id": uint(data, "gameid"),
    }
    if action != "GetRegionalData":
        fields["region_id"] = uint(data, "regionid")
        if action != "SubmitScores":
            fields["course_id"] = uint(data, "courseid")
        if action not in ("GetContestData", "GetTopTenRankings"):
            fields["profile_id"] = uint(data, "profileid")
    if action == "SubmitGhost":
        fields.update(file_id=uint(data, "fileid"), score=uint(data, "score"))
    if action == "SubmitScores":
        fields["score_mode"] = uint(data, "scoremode", 0)
        group = object_field(
            data, "ScoreDatas" if "ScoreDatas" in data else "scoredatas"
        )
        scores = []
        for entry in repeated(group, "ScoreData"):
            player = base64.b64decode(scalar(entry, "playerinfobase64"), validate=True)
            if len(player) != 80 or player[76] > 3:
                raise ValueError
            validate_mii(player[:76])
            scores.append(
                fnt.Score(
                    course_id=uint(entry, "courseid"),
                    time_ms=uint(entry, "time"),
                    player=player,
                )
            )
        fields["scores"] = scores
    command = fnt.RaceCommand.model_validate(fields)
    if action in RANKINGS:
        command.event_alias = command.course_id - 63
    return command
