"""FESL transactions over a persistent client or dedicated-server connection."""

import os
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.ea.frames import decode, encode
from core.contracts.gateway import Request, Response

from . import account
from . import data as storage
from .requests import FESLRequest
from .responses import FESLResponse


def _hello(server: bool, domain: str, timeout: int) -> dict[str, object]:
    return {
        "domainPartition.domain": domain,
        "domainPartition.subDomain": os.getenv(
            "UNISPY_FESL_SERVER_SUBDOMAIN", "bfwest-server"
        )
        if server
        else os.getenv("UNISPY_FESL_CLIENT_SUBDOMAIN", "bfwest-dedicated"),
        "activityTimeoutSecs": timeout,
        "curTime": datetime.now(UTC).strftime("%b-%d-%Y %H:%M:%S UTC"),
        "messengerIp": os.getenv("UNISPY_FESL_MESSENGER_HOST", "messaging.ea.com"),
        "messengerPort": os.getenv("UNISPY_FESL_MESSENGER_PORT", "13505"),
        "theaterIp": os.getenv("UNISPY_FESL_THEATER_HOST", "127.0.0.1"),
        "theaterPort": os.getenv("UNISPY_FESL_THEATER_SERVER_PORT", "18056")
        if server
        else os.getenv("UNISPY_FESL_THEATER_CLIENT_PORT", "18275"),
    }


def _title(db: Session, domain: str, txn: str) -> dict[str, object]:
    data = storage.select_fesl_title_data(db, {"domain": domain}).mappings().first()
    if txn == "GetTelemetryToken":
        return {
            "telemetryToken": data["telemetry_token"] if data else "",
            "enabled": data["telemetry_enabled"] if data else "",
            "disabled": data["telemetry_disabled"] if data else "",
            "filters": data["telemetry_filters"] if data else "",
        }
    sites = data["ping_sites"] if data else []
    fields: dict[str, object] = {
        "minPingSitesToPing": data["min_ping_sites_to_ping"] if data else 0,
        "pingSites.[]": len(sites),
    }
    for i, site in enumerate(sites):
        for attr in ("addr", "name", "type"):
            fields[f"pingSites.{i}.{attr}"] = site[attr]
    return fields


def _dispatch(db: Session, request: Request) -> Response:
    cid = request.connection_id
    if not cid:
        return Response(close=True)
    if request.method == "CLOSE":
        storage.delete_fesl_sessions(db, {"cid": cid})
        return Response()
    if request.method == "TICK":
        active = storage.select_fesl_sessions(db, {"cid": cid})
        if not active:
            return Response(close=True)
        return Response(
            body=encode(
                "fsys",
                0x80000000,
                {
                    "TXN": "MemCheck",
                    "memcheck.[]": 0,
                    "type": 0,
                    "salt": 0,
                    "result": "",
                },
            )
        )
    timeout = int(os.getenv("UNISPY_FESL_ACTIVITY_TIMEOUT_SECS", "240"))
    if not 1 <= timeout <= 86400 or request.method not in {"OPEN", "TCP"}:
        return Response(close=True)
    if request.method == "OPEN":
        storage.delete_fesl_sessions_dispatch(db)
    # A TCP frame renews the lease, a server heartbeat does not. The upsert locks
    # the connection so simultaneous requests cannot reuse a sequence number.
    seq = storage.insert_fesl_sessions(db, {"cid": cid, "timeout": timeout})
    if seq is None:
        return Response(close=True)
    if request.method == "OPEN":
        return Response()
    frame = decode(request.body)
    domain = os.getenv("UNISPY_FESL_DOMAIN", "eagames")
    txn = frame.get("TXN")
    fields: dict[str, object] = {"TXN": txn}
    if any(k.lower() == "tid" for k in frame.fields):
        fields["TID"] = frame.tid
    match (frame.kind, txn):
        case ("fsys", "Goodbye"):
            fields.update(reason="GOODBYE_CLIENT_NORMAL", message="n/a")
            storage.delete_fesl_sessions_2(db, {"cid": cid})
            return Response(body=encode("fsys", frame.identifier, fields), close=True)
        case ("fsys", "Hello"):
            fields.update(_hello(request.path == "/server", domain, timeout))
        case ("fsys", "GetPingSites") | ("acct", "GetTelemetryToken"):
            fields.update(_title(db, domain, txn))
        case ("acct", _):
            reply = account.reply(db, cid, frame)
            if reply is None:
                return Response()
            fields.update(reply)
        case _:
            return Response()
    seq = ((seq + 1) & 0xFFFFFFFF) or 1
    storage.update_fesl_sessions(db, {"seq": seq, "cid": cid})
    return Response(body=encode(frame.kind, 0x80000000 | seq, fields))


class FESLHandler(HandlerBase[FESLRequest]):
    _request: FESLRequest
    _result: Response
    response: FESLResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        self._result = self._process(self._session, self._request)

    def _process(self, db: Session, request: FESLRequest) -> Response:
        try:
            with db.begin_nested():
                return _dispatch(db, request)
        except ValueError:
            return Response(close=True)
