from xml.etree import ElementTree as ET

from core.contracts.gateway import Response
from frontends.library.transport.xml import render

from ..abstractions.contracts import ResponseBase
from . import results


class Direct2GameResponse(ResponseBase):
    _result: results.Direct2GameResult

    def __init__(self, result: results.Direct2GameResult) -> None:
        assert isinstance(result, results.Direct2GameResult)
        super().__init__(result)

    def build(self) -> None:
        if not self._result.command_name:
            self.sending_buffer = Response.model_validate(
                self._result, from_attributes=True
            )
            return
        self.sending_buffer = build_reply(self._result)


def build_reply(data: results.Direct2GameResult) -> Response:
    envelope = ET.Element(
        "soap:Envelope", {"xmlns:soap": "http://schemas.xmlsoap.org/soap/envelope/"}
    )
    response = ET.SubElement(
        ET.SubElement(envelope, "soap:Body"),
        data.command_name + "Response",
        xmlns="http://gamespy.net/commerce/2009/02",
    )
    result = ET.SubElement(response, data.command_name + "Result")
    render(result, {"status": {"code": data.code, "message": data.message}})
    from .presentation import present

    render(result, present(data.payload))
    return Response(
        headers={"content-type": "text/xml; charset=utf-8"},
        body=ET.tostring(
            envelope, encoding="utf-8", xml_declaration=True, short_empty_elements=False
        ),
    )
