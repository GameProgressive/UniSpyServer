"""Exercise SOAP dispatch without contacting a Backend."""

from unittest.mock import Mock, patch

import pytest
import xmltodict

from core.configs import CONFIG
from core.contracts.http_data import HttpData
from core.contracts.web_services.direct2game.requests import GetStoreAvailabilityRequest
from core.contracts.web_services.direct2game.results import GetStoreAvailabilityResult
from frontends.gamespy.protocols.web_services.abstractions.contracts import SoapAction
from frontends.gamespy.protocols.web_services.applications.client import Client
from frontends.gamespy.protocols.web_services.modules.direct2game.applications.handlers import (
    GetStoreAvailabilityHandler,
)
from frontends.gamespy.protocols.web_services.modules.direct2game.contracts.responses import (
    GetStoreAvailabilityResponse,
)
from frontends.web.router import Router


@pytest.mark.parametrize(
    "path", ["/Direct2Game/Direct2Game.asmx", "/CommerceService/CommerceService.asmx"]
)
@pytest.mark.parametrize("enabled", [True, False])
def test_single_decode_and_business_payload(path, enabled, monkeypatch):
    monkeypatch.setattr(CONFIG.frontend, "forward_raw_request", enabled)
    router = Router({"WebServices": "web"})
    assert router.resolve("localhost", path) == "web"
    client = Mock(spec=Client)
    message = HttpData(
        path=path,
        headers={"GameID": "17"},
        body=(
            "<Envelope><Body><GetStoreAvailability><gameid>17</gameid>"
            "<version>1</version><region>US</region><accesstoken>local</accesstoken>"
            "<extra>never forward</extra></GetStoreAvailability></Body></Envelope>"
        ),
    )
    switcher = Client._create_switcher(client, message)
    with patch.object(xmltodict, "parse", wraps=xmltodict.parse) as parse:
        switcher._process_raw_request()
        [(name, action)] = switcher._requests
        handler = switcher._create_cmd_handlers(name, action)
        parse.assert_called_once_with(message.body)
    assert isinstance(handler, GetStoreAvailabilityHandler)
    assert isinstance(handler._request, GetStoreAvailabilityRequest)
    payload = handler._request.model_dump(mode="json")
    assert {"raw_request", "request_dict", "extra"}.isdisjoint(payload)
    if enabled:
        snapshot = payload["debug_request"]
        assert snapshot["raw_request"]["body"] == message.body
        assert snapshot["raw_request"]["headers"] == message.headers
        assert snapshot["request_dict"]["extra"] == "never forward"
        assert snapshot["command_name"] == "GetStoreAvailability"
    else:
        assert payload.get("debug_request") is None
        assert "never forward" not in str(payload)
    request = GetStoreAvailabilityRequest.model_validate(payload)
    assert request.game_id == 17 and request.region == "US"
    assert handler._result_cls is GetStoreAvailabilityResult
    response = GetStoreAvailabilityResponse(
        GetStoreAvailabilityResult(command_name=request.command_name, headers={})
    )
    response.build()
    assert response.sending_buffer.body.endswith(
        "<GetStoreAvailabilityResult><status><code>0</code></status>"
        "<storestatusid>10</storestatusid></GetStoreAvailabilityResult>"
    )


@pytest.mark.parametrize("service", ["Catalog", "Account", "Purchase"])
def test_commerce_services_keep_the_dedicated_client(service):
    router = Router({"Direct2Game": "commerce", "WebServices": "web"})
    assert router.resolve("localhost", f"/{service}Service.svc") == "commerce"


@pytest.mark.parametrize("body", ["", "<First/><Second/>"])
def test_reject_missing_or_multiple_actions(body):
    with pytest.raises(ValueError):
        SoapAction.decode(
            HttpData(path=None, headers={}, body=f"<Envelope><Body>{body}</Body></Envelope>")
        )


@pytest.mark.parametrize("enabled", [True, False])
@pytest.mark.parametrize("listener", ["Direct2Game", "Brigades"])
def test_svc_debug_snapshot(listener, enabled, monkeypatch):
    from core.contracts.gateway import Request
    from frontends.gamespy.protocols.brigades.contracts.requests import BrigadesRequest
    from frontends.gamespy.protocols.direct2game.contracts.requests import Direct2GameRequest

    monkeypatch.setattr(CONFIG.frontend, "forward_raw_request", enabled)
    commerce = listener == "Direct2Game"
    parser = Direct2GameRequest if commerce else BrigadesRequest
    packet = Request(
        method="POST",
        path="/catalogservice.svc" if commerce else "/BrigadesService.svc",
        headers={"sessiontoken": "test-ticket", "cookie": "test-cookie"},
        query="test=query",
        body=b"<Envelope><Body><Unknown><id>17</id></Unknown></Body></Envelope>",
    )
    fields = packet.model_dump(mode="json")
    fields["listener"] = listener
    parsed = parser.gs_parse(fields)
    payload = parsed.model_dump(mode="json", exclude_unset=True)
    assert {"body", "query", "headers"}.isdisjoint(payload)
    if not commerce:
        assert payload["session_token"] == "test-ticket"
    if enabled:
        snapshot = payload["debug_request"]
        assert snapshot["request_dict"] == {"id": "17"}
        assert snapshot["raw_request"]["body"] == packet.body.decode()
        assert snapshot["raw_request"]["headers"] == packet.headers
        assert snapshot["raw_request"]["query"] == packet.query
    else:
        assert "debug_request" not in payload
        assert "test-cookie" not in str(payload)
