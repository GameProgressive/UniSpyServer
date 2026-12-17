"""Direct2Game catalog, account, purchase and update SOAP endpoints."""

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import core.contracts.gamespy.direct2game_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.gamespy.certificate import verify
from backends.protocols.gamespy.partner import allows_title
from core.contracts.gamespy.direct2game_results import Direct2GameResult

from . import catalog, orders, wire
from . import data as storage
from .requests import Direct2GameRequest
from .responses import Direct2GameResponse


def _actor(
    db: Session, command: fnt.Direct2GameCommand, game: int | None
) -> int | None:
    if not command.certificate or not command.proof:
        return None
    return verify(
        db,
        {key: value.strip() for key, value in command.certificate.items()},
        command.proof.strip(),
        game,
    )


def _lookup(
    db: Session, command: fnt.Direct2GameCommand, data: dict
) -> Direct2GameResult:
    # The SDK omits gameid on this action. Authenticate the caller before
    # resolving the title through an order owned by that profile.
    action = "GetPlacedOrder"
    root = command.root_order_id
    if not root:
        raise ValueError("Missing order ID")
    actor = _actor(db, command, None)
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


def _dispatch(db: Session, command: fnt.Direct2GameCommand) -> Direct2GameResult:
    action = command.command_name
    if command.malformed:
        raise ValueError
    data = {}
    if action == "GetPlacedOrder":
        return _lookup(db, command, data)
    game = command.game_id
    if game is None:
        raise ValueError
    if action in wire.PUBLIC:
        catalog.browse(db, action, command, game, data)
        return wire.reply(action, data)

    if action in ("GetOrderTotal", "PlaceOrder") and not command.order:
        raise ValueError
    order = command.order.model_dump() if command.order else {}
    root = command.root_order_id
    file_id, package = command.file_id, command.package_id
    valid, required = command.valid_only, command.required_only
    versions = {(item, url): version for item, url, version in command.downloads}
    actor = _actor(db, command, game)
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
            orders.history(db, actor, game, command.access_token, data)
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
    _result: Direct2GameResult
    response: Direct2GameResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        self._result = self._process(self._session, self._request.data)

    def _process(
        self, db: Session, request: fnt.Direct2GameRequest
    ) -> Direct2GameResult:
        if request.path not in wire.ENDPOINTS:
            return Direct2GameResult(status=404)
        if request.method == "GET":
            return Direct2GameResult(
                body=b"GameSpy Direct2Game endpoint",
                headers={"content-type": "text/plain; charset=utf-8"},
            )
        if request.method != "POST":
            return Direct2GameResult(status=405)
        if len(request.body) > 2 * 1024**2:
            return Direct2GameResult(status=413)
        try:
            operation = wire.parse(request)
        except ValueError:
            return Direct2GameResult(status=400, body=b"Invalid SOAP request")
        try:
            with db.begin_nested():
                return _dispatch(db, request.command)
        except ValueError:
            return wire.reply(operation, code=1, message="Malformed request")
        except SQLAlchemyError:
            return wire.reply(operation, code=1, message="Server error")
