"""Translate SDK StatisticsService SOAP requests and responses."""

from xml.etree import ElementTree as ET

from core.contracts.web_services.altas.statistics import SCOPES
from frontends.gamespy.library.abstractions.contracts import ResponseBase
from frontends.gamespy.library.network.http_data import HttpData

from ..aggregates.enums import NAMESPACE
from ..contracts.results import StatisticsResult


class StatisticsResponse(ResponseBase):
    _result: StatisticsResult

    def __init__(self, result: StatisticsResult) -> None:
        assert isinstance(result, StatisticsResult)
        super().__init__(result)

    def build(self) -> None:
        data = self._result
        code = {
            "ok": 0,
            "unauthorized": 90,
            "unknown_query": 102,
            "wrong_scope": 101,
            "invalid": 2,
        }[data.outcome]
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
        ET.SubElement(status, "number").text = str(code)
        ET.SubElement(status, "message").text = (
            "Statistics query failed" if code else "Success"
        )
        categories = ET.SubElement(result, "categories")
        if not code:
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
