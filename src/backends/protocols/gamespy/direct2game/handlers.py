"""Direct2Game catalog, account, purchase and update SOAP endpoints."""

from xml.etree import ElementTree as ET

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import core.contracts.gamespy.direct2game_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.gamespy.certificate import verify
from backends.protocols.gamespy.partner import allows_title
from core.contracts.gateway import Response

from . import catalog, orders, wire
from . import data as storage
from .requests import Direct2GameRequest
from .responses import Direct2GameResponse


def _actor(db: Session, request: ET.Element, game: int | None) -> int | None:
    try:
        certificate = wire.child(request, "certificate")
        proof = wire.field(request, "proof")
    except ValueError:
        return None
    values = {
        field.tag: (field.text or "").strip() for field in certificate if not len(field)
    }
    if len(values) != len(certificate):
        return None
    return verify(db, values, proof, game)


def _lookup(db: Session, request: ET.Element, data: ET.Element) -> Response:
    # The SDK omits gameid on this action. Authenticate the caller before
    # resolving the title through an order owned by that profile.
    action = "GetPlacedOrder"
    root = wire.field(request, "rootorderid")
    if not root:
        raise ValueError("Missing order ID")
    actor = _actor(db, request, None)
    if actor is None:
        return wire.reply(action, code=3, message="Invalid certificate")
    game = storage.select_direct2game_orders(db, {"root": root, "actor": actor}).first()
    if (
        not game
        or not allows_title(db, actor, game.game_name)
        or not orders.placed(db, actor, game.game_id, root, data)
    ):
        return wire.reply(action, code=1, message="Placed order not found")
    return wire.reply(action, data)


def _dispatch(db: Session, operation: ET.Element) -> Response:
    action = operation.tag
    request = wire.child(operation, "request")
    data = ET.Element("payload")
    if action == "GetPlacedOrder":
        return _lookup(db, request, data)
    game = wire.number(request, "gameid")
    root = ""
    order = {}
    versions = {}
    if action in wire.PUBLIC:
        catalog.browse(db, action, request, game, data)
        return wire.reply(action, data)

    # Validate optional fields too. Malformed inputs have a different SOAP status
    # from well-formed requests carrying an invalid certificate.
    if action in ("GetOrderTotal", "PlaceOrder"):
        root, order = wire.order_input(request)
    valid = action == "GetUserCreditCards" and wire.flag(request, "returnvalidonly")
    required = action == "CheckForContentUpdates" and wire.flag(request, "requiredonly")
    if action == "CheckForContentUpdates":
        versions = wire.installed(request)
    file_id = wire.number(request, "fileid") if action == "GetDownloadInfo" else 0
    package = (
        wire.number(request, "packageid") if action == "GetItemActivationData" else 0
    )
    actor = _actor(db, request, game)
    if actor is None:
        return wire.reply(action, code=3, message="Invalid certificate")

    match action:
        case "GetUserCreditCards":
            catalog.accounts(db, actor, game, valid, data)
        case "GetOrderTotal":
            orders.quote(db, actor, game, order, data)
        case "PlaceOrder":
            if not orders.place(db, actor, game, root, order, data):
                return wire.reply(action, code=1, message="Quoted order not found")
        case "GetPurchaseHistory":
            orders.history(
                db, actor, game, wire.field(request, "accesstoken", ""), data
            )
        case "GetDownloadInfo":
            catalog.download(db, actor, game, file_id, data)
        case "GetItemActivationData":
            if not catalog.activation(db, actor, game, package, data):
                return wire.reply(action, code=1, message="Activation data not found")
        case "CheckForContentUpdates":
            catalog.updates(db, actor, game, required, versions, data)
        case _:
            raise ValueError("Unknown command")
    return wire.reply(action, data)


class Direct2GameHandler(HandlerBase[Direct2GameRequest]):
    _request: Direct2GameRequest
    _result: Response
    response: Direct2GameResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        self._result = self._process(self._session, self._request.data)

    def _process(self, db: Session, request: fnt.Direct2GameRequest) -> Response:
        if request.path not in wire.ENDPOINTS:
            return Response(status=404)
        if request.method == "GET":
            return Response(
                body=b"GameSpy Direct2Game endpoint",
                headers={"content-type": "text/plain; charset=utf-8"},
            )
        if request.method != "POST":
            return Response(status=405)
        if len(request.body) > 2 * 1024**2:
            return Response(status=413)
        try:
            operation = wire.parse(request)
        except (ET.ParseError, ValueError):
            return Response(status=400, body=b"Invalid SOAP request")
        try:
            with db.begin_nested():
                return _dispatch(db, operation)
        except ValueError:
            return wire.reply(operation.tag, code=1, message="Malformed request")
        except SQLAlchemyError:
            return wire.reply(operation.tag, code=1, message="Server error")
