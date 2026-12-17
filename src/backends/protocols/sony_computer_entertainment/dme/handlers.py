"""DME connection admission, SCE-RT relay, MGCL and NAT address probes."""

from core.settings import runtime_options
from ipaddress import IPv4Address
from struct import pack

from sqlalchemy import RowMapping
from sqlalchemy.orm import Session

import core.contracts.sony_computer_entertainment.dme_requests as fnt
from backends.library.abstractions.contracts import DataResponse
from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.sony_computer_entertainment.medius import (
    Channel,
    authenticate,
    load,
    load_by_id,
    token_hash,
)
from backends.services.relay.routing import recipients
from core.contracts.gateway import Request
from core.contracts.sony_computer_entertainment import dme_commands as api
from core.contracts.sony_computer_entertainment.commands import (
    Application,
    Record,
    RelaySource,
    record,
)
from core.contracts.sony_computer_entertainment.commands import Push as Delivery
from core.contracts.sony_computer_entertainment.commands import Reply as Response
from core.contracts.sony_computer_entertainment.medius import fixed
from core.contracts.sony_computer_entertainment.medius_lobby_server import (
    address,
    net_info,
)

from . import data as storage
from . import requests as req
from . import responses as res


def _count(db: Session, world: int | None) -> int:
    if world is None:
        return 1
    return storage.select_dme_clients(db, {"world": world}).scalar_one()


def _admit(
    db: Session, request: Request, channel: Channel, kind: int, data: Application
) -> Response:
    if kind not in (0, 0x15) or data.size not in (106, 107):
        return Response(close=True)
    world, app = data.world, data.app
    if kind == 0 and data.size == 107:
        world = None  # Medius 1.08 MGCL server, without a game client slot.
    session, access = data.key, data.access
    account = authenticate(db, app, session, access)
    if account is None:
        return Response(close=True)

    params = {
        "connection": request.connection_id,
        "world": world,
        "account": account,
        "app": app,
        "ip": request.client_ip,
    }
    slot = 0
    deliveries = []
    if world is not None:
        # Serialize slot allocation with MLS world closure and other admissions.
        allowed = storage.select_mls_game_worlds(db, params).scalar()
        if not allowed:
            return Response(close=True)
        clients = storage.select_dme_clients_admit(db, params).all()
        used = {c.player_id for c in clients}
        old = next((c for c in clients if c.accountid == account), None)
        slot = next(
            (i for i in range(10) if i not in used), old.player_id if old else -1
        )
        if slot < 0:
            return Response(close=True)
        if old:
            storage.delete_dme_clients(db, {"old": old.connection_id})
            deliveries.append(Delivery(connection_id=old.connection_id, close=True))
    storage.insert_dme_clients(
        db,
        {**params, "slot": slot, "ready": world is None, "token": token_hash(access)},
    )
    channel.account_id, channel.app_id = account, app
    channel.session_key, channel.access_key = session, access
    channel.established = True
    channel.save(db)
    count = _count(db, world)
    accept = pack("<BBBHH", 1, 8, 16, slot, count) + fixed(request.client_ip, 16)
    records = [record(7, accept)]
    if world is not None:
        records.append(record(0x18, address("DME_UDP", 10079)))
    else:
        records.append(record(0x1A, pack("<H", count)))
    return Response(records=records, deliveries=deliveries)


def _deliver(
    db: Session,
    client: RowMapping,
    kind: int,
    payload: bytes,
    flag: int,
    *,
    mask: int = -1,
    udp_port: int | None = None,
) -> list[Delivery]:
    peers = storage.select_dme_clients_deliver(
        db, {"world": client["world_id"], "source": client["player_id"], "flag": flag}
    ).mappings()
    source = RelaySource(
        player_id=client["player_id"],
        peer_ip=client["peer_ip"] if kind in (8, 9) else "",
    )
    deliveries = []
    for peer in recipients(
        peers, client["player_id"], lambda row: row["player_id"], mask
    ):
        if udp_port is not None:
            if peer["udp_ip"]:
                deliveries.append(
                    Delivery(
                        host=peer["udp_ip"],
                        port=peer["udp_port"],
                        source_port=udp_port,
                        tag=kind,
                        source=source,
                        body=payload,
                    )
                )
            continue
        target = load_by_id(db, peer["connection_id"], "dme")
        if target:
            deliveries.append(
                Delivery(
                    connection_id=target.connection_id,
                    tag=kind,
                    source=source,
                    body=payload,
                )
            )
    return deliveries


def _notify(db: Session, client: RowMapping, joined: bool) -> list[Delivery]:
    return _deliver(db, client, 8 if joined else 9, b"", 8)


def _relay(
    db: Session,
    client: RowMapping,
    kind: int,
    packet: Application,
    udp_port: int | None = None,
) -> list[Delivery]:
    """Broadcast, single recipient or bit list. Always replace the source id."""
    if client["world_id"] is None or not client["ready"]:
        return []
    if kind == 2:
        flag, mask = 1, -1
    elif kind == 3 and not packet.malformed and 0 <= packet.target < 10:
        flag, mask = 4, 1 << packet.target
    elif kind == 4 and not packet.malformed:
        flag, mask = 2, packet.mask
    else:
        return []
    payload = packet.content
    if len(payload) > 8190:
        return []
    return _deliver(
        db,
        client,
        3,
        payload,
        flag,
        mask=mask,
        udp_port=udp_port,
    )


def _bind(db: Session, request: Request, data: Application, ip: bytes) -> list[Record]:
    if data.size < 17:
        return []
    world, app, slot = data.world, data.app, data.target
    params = {
        "ip": request.client_ip,
        "port": request.client_port,
        "world": world,
        "app": app,
        "slot": slot,
    }
    # An endpoint must be unambiguous across worlds. Accept retransmissions
    # from the same endpoint, but don't let another UDP sender steal a binding.
    storage.select_bind(
        db, {"endpoint": f"dme:{request.client_ip}:{request.client_port}"}
    )
    bound = storage.update_dme_clients(db, params).scalar()
    if not bound:
        return []
    return [
        record(
            0x19,
            pack(
                "<BBBHH4sH", 1, 8, 16, slot, _count(db, world), ip, request.client_port
            ),
        )
    ]


class ServiceHandler(HandlerBase[req.RequestBase]):
    _request: req.RequestBase
    _result: api.Reply
    response: DataResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        reply = self.run(self._session, self._request.data)
        self._result = (
            type(self)
            .__annotations__["_result"]
            .model_validate(reply, from_attributes=True)
        )

    def run(self, db: Session, request: fnt.RequestBase) -> Response:
        channel = load(db, request, "dme")
        if not channel.established:
            return Response(close=True)
        params = {"id": channel.connection_id}
        client = storage.select_dme_clients_handle(db, params).mappings().first()
        if (
            not client
            or authenticate(db, channel.app_id, channel.session_key, channel.access_key)
            != client["accountid"]
        ):
            return _close(db, channel)

        return self.execute(db, request, channel, client, request.command.application)

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        ch: Channel,
        client: RowMapping,
        payload: Application,
    ) -> Response:
        raise NotImplementedError


def _game_session(ch: Channel, code: int, payload: Application) -> Response:
    info = net_info("DME", 0, ch.session_key, ch.access_key)
    return Response(
        records=[record(10, pack("<H", code) + payload.message_id + bytes(6) + info)]
    )


def _close(db: Session, channel: Channel) -> Response:
    client = (
        storage.delete_dme_clients_close(db, {"id": channel.connection_id})
        .mappings()
        .first()
    )
    channel.drop(db)
    result = Response(close=True)
    if client and client["ready"] and client["world_id"] is not None:
        result.deliveries = _notify(db, client, False)
    return result


def _ready(
    db: Session, channel: Channel, client: RowMapping, kind: int, data: Application
) -> Response:
    params = {"id": channel.connection_id}
    result = Response()
    if (
        kind in (0x17, 0x21, 0x23)
        and client["world_id"] is not None
        and not client["ready"]
    ):
        storage.update_dme_clients_handle(db, params)
        result.deliveries = _notify(db, client, True)
    if kind in (0x17, 0x23) and client["world_id"] is not None:
        version = runtime_options.get("UNISPY_DME_SERVER_VERSION", "2.10.0009")
        result.records = [
            record(0x1A, pack("<H", _count(db, client["world_id"]))),
            record(10, bytes(2) + fixed(version, 16)),
        ]
    elif kind in (0x0D, 0x21):
        flag = data.mask
        storage.update_dme_clients_4(db, {**params, "flag": flag})
        if kind == 0x21:
            result.records = [
                record(0x26, pack("<BI", 4, 0)),
                record(0x18, address("DME_UDP", 10079)),
            ]
    return result


class ConnectHandler(ServiceHandler):
    _request: req.ConnectRequest
    _result: api.ConnectResult
    response: res.ConnectResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Response:
        ch = load(db, request, "dme")
        ch.save(db)
        return api.Reply(client_index=ch.client_index, count=ch.count)


class DisconnectHandler(ServiceHandler):
    _request: req.DisconnectRequest
    _result: api.DisconnectResult
    response: res.DisconnectResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Response:
        ch = load(db, request, "dme")
        return _close(db, ch)


class KeepAliveHandler(ServiceHandler):
    _request: req.KeepAliveRequest
    _result: api.KeepAliveResult
    response: res.KeepAliveResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Response:
        load(db, request, "dme")
        return Response()


class EchoHandler(ServiceHandler):
    _request: req.EchoRequest
    _result: api.EchoResult
    response: res.EchoResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        ch: Channel,
        client: RowMapping,
        payload: Application,
    ) -> Response:
        return Response(records=[record(5, request.command.payload)])


class AdmitServerHandler(ServiceHandler):
    _request: req.AdmitServerRequest
    _result: api.AdmitServerResult
    response: res.AdmitServerResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Response:
        ch = load(db, request, "dme")
        if ch.established:
            return _close(db, ch)
        return _admit(db, request, ch, request.command.tag, request.command.application)


class AdmitPlayerHandler(ServiceHandler):
    _request: req.AdmitPlayerRequest
    _result: api.AdmitPlayerResult
    response: res.AdmitPlayerResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Response:
        ch = load(db, request, "dme")
        if ch.established:
            return _close(db, ch)
        return _admit(db, request, ch, request.command.tag, request.command.application)


class ReadyHandler(ServiceHandler):
    _request: req.ReadyRequest
    _result: api.ReadyResult
    response: res.ReadyResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        ch: Channel,
        client: RowMapping,
        payload: Application,
    ) -> Response:
        return _ready(db, ch, client, 23, payload)


class ReadyRequireHandler(ServiceHandler):
    _request: req.ReadyRequireRequest
    _result: api.ReadyRequireResult
    response: res.ReadyRequireResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        ch: Channel,
        client: RowMapping,
        payload: Application,
    ) -> Response:
        return _ready(db, ch, client, 35, payload)


class ReadyTcpHandler(ServiceHandler):
    _request: req.ReadyTcpRequest
    _result: api.ReadyTcpResult
    response: res.ReadyTcpResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        ch: Channel,
        client: RowMapping,
        payload: Application,
    ) -> Response:
        return _ready(db, ch, client, 33, payload)


class SetReceiveFlagHandler(ServiceHandler):
    _request: req.SetReceiveFlagRequest
    _result: api.SetReceiveFlagResult
    response: res.SetReceiveFlagResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        ch: Channel,
        client: RowMapping,
        payload: Application,
    ) -> Response:
        return _ready(db, ch, client, 13, payload)


class BroadcastHandler(ServiceHandler):
    _request: req.BroadcastRequest
    _result: api.BroadcastResult
    response: res.BroadcastResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        ch: Channel,
        client: RowMapping,
        payload: Application,
    ) -> Response:
        return Response(deliveries=_relay(db, client, 2, payload))


class UnicastHandler(ServiceHandler):
    _request: req.UnicastRequest
    _result: api.UnicastResult
    response: res.UnicastResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        ch: Channel,
        client: RowMapping,
        payload: Application,
    ) -> Response:
        return Response(deliveries=_relay(db, client, 3, payload))


class MulticastHandler(ServiceHandler):
    _request: req.MulticastRequest
    _result: api.MulticastResult
    response: res.MulticastResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        ch: Channel,
        client: RowMapping,
        payload: Application,
    ) -> Response:
        return Response(deliveries=_relay(db, client, 4, payload))


class EndGameHandler(ServiceHandler):
    _request: req.EndGameRequest
    _result: api.EndGameResult
    response: res.EndGameResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        ch: Channel,
        client: RowMapping,
        payload: Application,
    ) -> Response:
        if payload.size >= 23:
            storage.update_dme_clients_mgcl(db, {"cid": ch.connection_id})
        return Response()


class StartGameHandler(ServiceHandler):
    _request: req.StartGameRequest
    _result: api.StartGameResult
    response: res.StartGameResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        ch: Channel,
        client: RowMapping,
        payload: Application,
    ) -> Response:
        if payload.size < 58:
            return Response()
        app = payload.app
        if app > 0 and app != ch.app_id:
            return Response(
                records=[
                    record(
                        10,
                        pack("<H", 0x0403) + payload.message_id + pack("<i158x", -13),
                    )
                ]
            )
        storage.update_dme_clients_2(db, {"cid": ch.connection_id})
        return _game_session(ch, 0x0403, payload)


class BeginGameSessionHandler(ServiceHandler):
    _request: req.BeginGameSessionRequest
    _result: api.BeginGameSessionResult
    response: res.BeginGameSessionResponse

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        ch: Channel,
        client: RowMapping,
        payload: Application,
    ) -> Response:
        if payload.size < 78:
            return Response()
        storage.update_dme_clients_3(db, {"cid": ch.connection_id})
        return _game_session(ch, 0x0203, payload)


class AddressProbeHandler(ServiceHandler):
    _request: req.AddressProbeRequest
    _result: api.AddressProbeResult
    response: res.AddressProbeResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Response:
        if ":" in request.client_ip:
            return Response()
        return Response(
            body=IPv4Address(request.client_ip).packed + pack(">H", request.client_port)
        )


class BindAddressHandler(ServiceHandler):
    _request: req.BindAddressRequest
    _result: api.BindAddressResult
    response: res.BindAddressResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Response:
        if ":" in request.client_ip:
            return Response()
        return Response(
            records=_bind(
                db,
                request,
                request.command.application,
                IPv4Address(request.client_ip).packed,
            )
        )


class EchoDatagramHandler(ServiceHandler):
    _request: req.EchoDatagramRequest
    _result: api.EchoDatagramResult
    response: res.EchoDatagramResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Response:
        return Response(records=[record(5, request.command.payload)])


class BroadcastDatagramHandler(ServiceHandler):
    _request: req.BroadcastDatagramRequest
    _result: api.BroadcastDatagramResult
    response: res.BroadcastDatagramResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Response:
        source = (
            storage.select_dme_clients_udp(
                db, {"ip": request.client_ip, "port": request.client_port}
            )
            .mappings()
            .first()
        )
        if not source:
            return Response()
        return Response(
            deliveries=_relay(
                db,
                source,
                request.command.tag,
                request.command.application,
                request.server_port,
            )
        )


class UnicastDatagramHandler(ServiceHandler):
    _request: req.UnicastDatagramRequest
    _result: api.UnicastDatagramResult
    response: res.UnicastDatagramResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Response:
        source = (
            storage.select_dme_clients_udp(
                db, {"ip": request.client_ip, "port": request.client_port}
            )
            .mappings()
            .first()
        )
        if not source:
            return Response()
        return Response(
            deliveries=_relay(
                db,
                source,
                request.command.tag,
                request.command.application,
                request.server_port,
            )
        )


class MulticastDatagramHandler(ServiceHandler):
    _request: req.MulticastDatagramRequest
    _result: api.MulticastDatagramResult
    response: res.MulticastDatagramResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Response:
        source = (
            storage.select_dme_clients_udp(
                db, {"ip": request.client_ip, "port": request.client_port}
            )
            .mappings()
            .first()
        )
        if not source:
            return Response()
        return Response(
            deliveries=_relay(
                db,
                source,
                request.command.tag,
                request.command.application,
                request.server_port,
            )
        )
