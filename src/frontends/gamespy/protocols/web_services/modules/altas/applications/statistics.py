"""Translate SDK StatisticsService SOAP requests and responses."""

from xml.etree import ElementTree as ET

from core.contracts.web_services.altas.statistics import SCOPES, StatisticsResult
from frontends.gamespy.library.abstractions.contracts import ResponseBase
from frontends.gamespy.library.network.http_data import HttpData
from frontends.gamespy.protocols.web_services.abstractions.contracts import RequestBase
from frontends.gamespy.protocols.web_services.abstractions.handler import CmdHandlerBase

NAMESPACE = "http://gamespy.net/atlas/services/dataservice/2010/11"


def parse_query(raw: HttpData) -> RequestBase:
    request = RequestBase.gs_parse(raw)
    params = request.request_dict.get("request", request.request_dict)
    if not isinstance(params, dict):
        request.request_dict = {}
        return request
    query = {
        key: params[key] for key in ("gameid", "version", "queryid") if key in params
    }
    pairs = params.get("parameters")
    if pairs is not None:
        try:
            items = pairs["parameter"]
            if not isinstance(items, list):
                items = [items]
            values = {item["name"]: item["value"] for item in items}
            if len(values) != len(items):
                raise ValueError("Duplicate parameter")
            query["parameters"] = values
        except (KeyError, TypeError, ValueError):
            # Invalid requests still receive a typed statistics error.
            query = {}
    request.request_dict = query
    return request


class StatisticsResponse(ResponseBase):
    _result: StatisticsResult

    def build(self) -> None:
        data = self._result
        scope = SCOPES[data.action]
        envelope = ET.Element(
            "soap:Envelope", {"xmlns:soap": "http://schemas.xmlsoap.org/soap/envelope/"}
        )
        content = ET.SubElement(
            ET.SubElement(envelope, "soap:Body"),
            data.action + "Response",
            xmlns=NAMESPACE,
        )
        result = ET.SubElement(content, data.action + "Result")
        status = ET.SubElement(result, "status")
        ET.SubElement(status, "number").text = str(data.status)
        ET.SubElement(status, "message").text = (
            "Statistics query failed" if data.status else "Success"
        )
        categories = ET.SubElement(result, "categories")
        if not data.status:
            category = ET.SubElement(categories, "c")
            ET.SubElement(category, "name").text = data.category
            container = (
                category
                if scope == "Game"
                else ET.SubElement(category, scope.lower() + "s")
            )
            if scope == "Game" and not data.rows:
                ET.SubElement(container, "stats")
            for row in data.rows:
                entity = container
                if scope != "Game":
                    tag = "p" if scope == "Player" else "t"
                    entity = ET.SubElement(container, tag)
                    ET.SubElement(entity, tag + "id").text = str(row.owner_id)
                stats = ET.SubElement(entity, "stats")
                ET.SubElement(stats, "s", n="GAMES", t="Int64", v=str(row.played))
                if scope == "Game":
                    continue
                ET.SubElement(stats, "s", n="GS_RANK", t="Int32", v=str(row.rank))
                if scope == "Player":
                    rating = (
                        "ELO"
                        if data.category == "Overall"
                        else "ELO_" + data.category.replace("_", "").upper()
                    )
                    ET.SubElement(stats, "s", n=rating, t="Int32", v=str(row.rating))
                for field in ("wins", "losses", "draws", "disconnects", "desyncs"):
                    ET.SubElement(
                        stats,
                        "s",
                        n=field.upper(),
                        t="Int64",
                        v=str(getattr(row, field)),
                    )
        body = ET.tostring(envelope, encoding="utf-8", xml_declaration=True)
        self.sending_buffer = HttpData(
            path=None,
            body=body.decode(),
            headers={
                "Content-Type": "text/xml; charset=utf-8",
                "Content-Length": len(body),
            },
        )


class StatisticsHandler(CmdHandlerBase):
    _result: StatisticsResult
    _response: StatisticsResponse
