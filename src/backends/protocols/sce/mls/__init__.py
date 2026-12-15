"""Medius Lobby Server (MLS) binary gateway."""

import struct

from sqlalchemy import text
from sqlalchemy.orm import Session

from backends.protocols.sce.medius import Channel, authenticate, load, token_hash
from core.contracts.gateway import Delivery, Request, Response
from core.contracts.sce.medius import cstr
from core.contracts.sce.mls import reply

from . import directory, games, lobby

_KEYED = {
    0x2B01,
    0x2501,
    0x2D01,
    0x3B01,
    0x2901,
    0x0501,
    0x1501,
    0x4701,
    0xF401,
    0xF301,
    0x8C01,
    0x8E01,
    0x1101,
    0x4C01,
    0x5001,
    0x4E01,
    0x9801,
    0x5401,
    0x7A01,
    0x7E01,
    0x0B04,
    0x3101,
    0x7C01,
    0x9601,
}


def _register(db: Session, channel: Channel) -> list[Delivery]:
    lobby.seed(db, channel.app_id)
    args = {
        "id": channel.connection_id,
        "account": channel.account_id,
        "app": channel.app_id,
        "token": token_hash(channel.access_key),
    }
    # Serialize simultaneous login attempts even before a connection row exists.
    db.execute(
        text(
            "SELECT accountid FROM sce.mas_accounts WHERE accountid=:account FOR UPDATE"
        ),
        args,
    )
    previous = db.scalar(
        text(
            "SELECT connection_id FROM sce.mls_connections WHERE accountid=:account FOR UPDATE"
        ),
        args,
    )
    if previous and channel.account_id is not None:
        games.leave(db, channel.account_id)
        db.execute(
            text("DELETE FROM sce.mls_connections WHERE accountid=:account"), args
        )
    db.execute(
        text(
            "INSERT INTO sce.mls_connections(accountid,connection_id,app_id,token_hash) VALUES (:account,:id,:app,:token)"
        ),
        args,
    )
    return [Delivery(connection_id=previous, close=True)] if previous else []


def _close(db: Session, channel: Channel) -> Response:
    args = {"id": channel.connection_id}
    account = db.scalar(
        text(
            "SELECT accountid FROM sce.mls_connections WHERE connection_id=:id FOR UPDATE"
        ),
        args,
    )
    if account is not None:
        games.leave(db, account)
        db.execute(
            text("DELETE FROM sce.mls_connections WHERE connection_id=:id"), args
        )
    channel.drop(db)
    return Response(close=True)


def _app(db: Session, channel: Channel, payload: bytes) -> Response:
    if len(payload) < 23:
        return Response()
    code = struct.unpack_from("<H", payload)[0]
    if code in _KEYED and (
        len(payload) < 40 or cstr(payload[23:40]) != channel.session_key
    ):
        return Response()
    if code in (0x0501, 0x1501):
        result = _close(db, channel)
        result.body = channel.encode(10, reply(payload, code + 0x100))
        return result
    if code == 0x3B01:
        return Response(deliveries=lobby.chat(db, channel, payload))
    if code in (0x2B01, 0x1504):
        items = lobby.listing(db, channel, payload, code == 0x1504)
    elif code == 0x2501:
        items = [lobby.join(db, channel, payload)]
    elif code in (0x2D01, 0xDC01):
        items = lobby.players(db, channel, payload, code == 0xDC01)
    elif code == 0xF401:
        items = [games.create(db, channel, payload)]
    elif code == 0xF301:
        items = [games.join(db, channel, payload)]
    elif code == 1:
        games.report(db, channel, payload)
        return Response()
    elif code in (0x2901, 0xEA01):
        items = games.listing(db, channel, payload, code == 0xEA01)
    else:
        items = directory.query(db, channel, code, payload)
    return Response(body=b"".join(channel.encode(10, item) for item in items))


def handle(db: Session, request: Request) -> Response:
    channel = load(db, request, "mls")
    if request.method == "OPEN":
        channel.save(db)
        return Response()
    if request.method == "CLOSE":
        return _close(db, channel)
    try:
        flight = channel.handshake(request)
        if flight is not None:
            deliveries = []
            if channel.established:
                channel.account_id = authenticate(
                    db, channel.app_id, channel.session_key, channel.access_key
                )
                if channel.account_id is None:
                    return _close(db, channel)
                deliveries = _register(db, channel)
            channel.save(db)
            return Response(body=flight, deliveries=deliveries)
        kind, data = channel.decode(request.body)
    except ValueError:
        return _close(db, channel)
    owner = db.scalar(
        text(
            "SELECT accountid FROM sce.mls_connections WHERE connection_id=:id FOR UPDATE"
        ),
        {"id": channel.connection_id},
    )
    if (
        kind in (1, 0x20)
        or owner is None
        or owner
        != authenticate(db, channel.app_id, channel.session_key, channel.access_key)
    ):
        return _close(db, channel)
    if kind == 5:
        return Response(body=channel.encode(5, data))
    if kind == 11:
        try:
            return _app(db, channel, data)
        except struct.error:
            # Bad fixed-width request fields should never tear down a lobby.
            return Response()
    return Response()
