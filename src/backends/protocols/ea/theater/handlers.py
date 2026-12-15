"""EA Theater discovery, game state and host notification."""

import os
import secrets
import time
from base64 import b64encode

from sqlalchemy.orm import Session

from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.ea.frames import Frame, decode, encode
from core.contracts.gateway import Delivery, Request, Response

from .data import Game, Store
from .requests import TheaterRequest
from .responses import TheaterResponse

_KEYS = {
    name.lower(): name
    for name in (
        "GID",
        "LID",
        "UGID",
        "IP",
        "PORT",
        "EKEY",
        "SECRET",
        "JOIN",
        "MAX-PLAYERS",
        "AP",
        "QUEUE-LENGTH",
        "PID",
        "UID",
        "R-UID",
        "R-U-accid",
        "CID",
        "NAME",
        "TICKET",
        "PTYPE",
        "PL",
        "R-USER",
        "R-INT-IP",
        "R-INT-PORT",
        "INT-IP",
        "INT-PORT",
    )
}


def _fields(frame: Frame) -> dict[str, str]:
    # Preserve spelling of game-specific extension keys.
    return {
        _KEYS.get(key.lower(), key): val[1:-1]
        if len(val) >= 2 and val.startswith('"') and val.endswith('"')
        else val
        for key, val in frame.fields.items()
        if key.lower() != "tid"
    }


def _create(store: Store, request: Request, frame: Frame) -> Response:
    data = _fields(frame)
    data.pop("GID", None)
    data["IP"] = request.client_ip
    data["EKEY"] = b64encode(secrets.token_bytes(16)).decode()
    data["SECRET"] = (
        data.get("SECRET", "").strip() or b64encode(secrets.token_bytes(64)).decode()
    )
    data.setdefault("LID", "1")
    data.setdefault("AP", "0")
    data.setdefault("QUEUE-LENGTH", "0")
    game = store.create(data)
    join = data.get("JOIN", "O")
    return Response(
        body=encode(
            "CGAM",
            frame.identifier,
            {
                "TID": frame.tid,
                "LID": "1",
                "GID": game.gid,
                "UGID": data.get("UGID", ""),
                "MAX-PLAYERS": data.get("MAX-PLAYERS", "0"),
                "EKEY": data["EKEY"],
                "SECRET": data["SECRET"],
                "JOIN": join,
                "J": join,
            },
        )
    )


def _enter(game: Game, frame: Frame, pid: str, player: dict[str, str]) -> Response:
    lobby = player.get("LID", "1")
    info = game.fields
    pl = info.get("PL", "PC")
    ip = info["IP"]
    port = info.get("PORT", "0")
    first = encode(
        "EGAM", frame.identifier, {"TID": frame.tid, "LID": lobby, "GID": game.gid}
    )
    second = encode(
        "EGEG",
        frame.identifier,
        {
            "TID": frame.tid,
            "PL": pl,
            "TICKET": 0,
            "PID": pid,
            "I": ip,
            "P": port,
            "HUID": 1,
            "EKEY": info["EKEY"],
            "INT-IP": info.get("INT-IP", ip),
            "INT-PORT": info.get("INT-PORT", port),
            "SECRET": info["SECRET"],
            "UGID": info.get("UGID", ""),
            "LID": lobby,
            "GID": game.gid,
        },
    )
    player.update(TID=frame.tid, LID=lobby, PL=pl)
    player.setdefault("TICKET", "0")
    player.setdefault("PTYPE", "P")
    for key in ("NAME", "UID", "R-USER", "R-UID", "R-U-accid"):
        player.setdefault(key, pid)
    for key in ("IP", "PORT"):
        player["INT-" + key] = player.setdefault("R-INT-" + key, player[key])
    notify = encode("EGRQ", frame.identifier, player)
    return Response(
        body=first + second,
        deliveries=[Delivery(connection_id=game.owner, body=notify)],
    )


def _game(store: Store, request: Request, frame: Frame) -> Response:
    if frame.kind == "CGAM":
        return _create(store, request, frame)
    if frame.kind in {"EGAM", "PENT", "UPLA"}:
        store.admission()
    data = _fields(frame)
    game = store.game(data.pop("GID", ""))
    if frame.kind == "GDAT":
        return Response(
            body=encode(
                "GDAT",
                frame.identifier,
                {
                    "TID": frame.tid,
                    "GID": game.gid,
                    "LID": game.fields["LID"],
                    **game.fields,
                },
            )
        )
    if frame.kind == "UGAM":
        data.pop("IP", None)
        store.update(game, data)
        return Response()
    pid = next(
        (
            data[k]
            for k in ("PID", "UID", "R-UID", "R-U-accid", "CID", "NAME")
            if data.get(k, "").strip()
        ),
        "",
    )
    data.update(
        GID=str(game.gid), PID=pid, IP=request.client_ip, PORT=str(request.client_port)
    )
    store.player(game, pid, frame.kind, data)
    if frame.kind == "EGAM":
        return _enter(game, frame, pid, data)
    if frame.kind == "UPLA":
        return Response()
    return Response(
        body=encode(frame.kind, frame.identifier, {"TID": frame.tid, "PID": pid})
    )


def _dispatch(db: Session, request: Request) -> Response:
    if request.method == "OPEN":
        return Response()
    if request.method != "UDP" and not request.connection_id:
        return Response(close=True)
    timeout = int(os.getenv("UNISPY_THEATER_ACTIVITY_TIMEOUT_SECS", "3600"))
    if not 1 <= timeout <= 86400:
        raise ValueError("Invalid Theater timeout")
    store = Store(db, request.connection_id, timeout)
    if request.method == "CLOSE":
        store.close()
        return Response()
    if request.method == "TICK":
        store.renew()
        return Response(body=encode("PING", 0, {"TID": 0}))
    frame = decode(request.body)
    if len(frame.tid.encode()) > 128:
        raise ValueError("Invalid Theater TID")
    fields: dict[str, object] = {"TID": frame.tid}
    match (request.method, frame.kind):
        case ("UDP", "ECHO"):
            fields.update(
                UGID=frame.get("UGID"),
                TYPE=1,
                ERR=0,
                UID=frame.get("UID"),
                IP=request.client_ip,
                PORT=request.client_port,
            )
        case ("UDP" | "TCP", "PING"):
            pass
        case ("TCP", "CONN"):
            fields.update(
                TIME=int(time.time()),
                activityTimeoutSecs=timeout,
                PROT=frame.get("PROT", "2"),
            )
        case ("TCP", "USER"):
            fields.update(CID=frame.get("CID"), NAME=frame.get("NAME"))
        case ("TCP", "CGAM" | "GDAT" | "UGAM" | "EGAM" | "PENT" | "PLVT" | "UPLA"):
            return _game(store, request, frame)
        case _:
            return Response()
    return Response(body=encode(frame.kind, frame.identifier, fields))


class TheaterHandler(HandlerBase[TheaterRequest]):
    _request: TheaterRequest
    _result: Response
    response: TheaterResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        self._result = self._process(self._session, self._request)

    def _process(self, db: Session, request: TheaterRequest) -> Response:
        try:
            with db.begin_nested():
                return _dispatch(db, request)
        except ValueError:
            return Response(close=request.method != "UDP")
