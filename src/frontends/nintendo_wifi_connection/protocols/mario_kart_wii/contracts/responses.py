from email.utils import formatdate
from xml.etree import ElementTree as ET

from core.contracts.nintendo_wifi_connection.http import Response
from frontends.library.transport.xml import render

from ..abstractions.contracts import ResponseBase
from . import results
from .requests import RANKINGS


class MKWRaceResponse(ResponseBase):
    sending_buffer: Response
    _result: results.MKWRaceResult

    def __init__(self, result: results.MKWRaceResult) -> None:
        assert isinstance(result, results.MKWRaceResult)
        super().__init__(result)

    def build(self) -> None:
        if self._result.modified is not None:
            self._result.headers = {
                "content-type": self._result.media_type,
                "last-modified": formatdate(self._result.modified, usegmt=True),
            }
        if self._result.distribution is not None:
            self._result.headers = {"content-type": "application/octet-stream"}
            from .formats import distmap

            try:
                self._result.body = distmap(*self._result.distribution)
            except ValueError:
                self.sending_buffer = Response(status=404)
                return
        if not self._result.command_name:
            self.sending_buffer = Response.model_validate(
                self._result, from_attributes=True
            )
            return
        self.sending_buffer = build_reply(self._result)


NAMESPACE = "http://gamespy.net/RaceService/"
ENVELOPE = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<soap:Envelope xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
    'xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">'
    "<soap:Body>"
)


def build_reply(data: results.MKWRaceResult) -> Response:
    action = data.command_name
    response = ET.Element(
        "RankingDataResponse" if action in RANKINGS else action + "Response",
        xmlns=NAMESPACE,
    )
    result = (
        response if action in RANKINGS else ET.SubElement(response, action + "Result")
    )
    code = result if action == "SubmitGhost" else ET.SubElement(result, "responseCode")
    code.text = {"ok": "0", "invalid": "7", "unavailable": "6"}[data.outcome]
    payload = data.model_dump(exclude_none=True)
    if "rankings" in payload:
        rows = payload["rankings"]
        import base64

        for row in rows:
            row["userdata"] = base64.b64encode(row["userdata"]).decode("ascii")
        render(
            result,
            {"dataArray": {"numrecords": len(rows), "data": {"RankingData": rows}}},
        )
    elif "regions" in payload:
        regions = payload["regions"]
        render(
            result,
            {"regioncount": len(regions), "regionDataArray": {"RegionData": regions}},
        )
    elif "ghosts" in payload:
        ghosts = [
            {
                "profileid": g["profile_id"],
                "courseid": g["course_id"],
                "level": g["level"],
                "rawdata": g["raw_data_hex"],
            }
            for g in payload["ghosts"]
        ]
        render(
            result,
            {
                "contestmessage": payload["contestmessage"],
                "specialmessage": payload["specialmessage"],
                "ghostcount": len(ghosts),
                "contestGhostDataArray": {"ContestGhostData": ghosts},
            },
        )
    xml = (
        ENVELOPE
        + ET.tostring(response, encoding="unicode", short_empty_elements=False)
        + "</soap:Body></soap:Envelope>"
    )
    return Response(
        body=xml.encode(), headers={"content-type": "text/xml; charset=utf-8"}
    )
