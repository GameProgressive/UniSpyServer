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
    code, _, message = {
        "ok": (0, 0, "Success"),
        "backend_error": (1, 0, "Backend error"),
        "invalid_certificate": (3, 0, "Invalid certificate"),
        "placed_order_not_found": (1, 0, "Placed order not found"),
        "quoted_order_not_found": (1, 0, "Quoted order not found"),
        "activation_data_not_found": (1, 0, "Activation data not found"),
        "malformed_request": (1, 0, "Malformed request"),
        "server_error": (1, 0, "Server error"),
    }[data.outcome]
    render(result, {"status": {"code": code, "message": message}})
    from .presentation import present

    render(result, present(data.payload))
    return Response(
        headers={"content-type": "text/xml; charset=utf-8"},
        body=ET.tostring(
            envelope, encoding="utf-8", xml_declaration=True, short_empty_elements=False
        ),
    )
