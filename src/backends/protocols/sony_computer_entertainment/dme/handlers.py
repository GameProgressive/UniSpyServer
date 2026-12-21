"""DME connection admission, SCE-RT relay, MGCL and NAT address probes."""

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
    RelaySource,
    Reply,
)
from core.contracts.sony_computer_entertainment.commands import Push as Delivery
from core.settings import runtime_options

from . import data as storage
from . import requests as req
from . import responses as res


def _count(db: Session, world: int | None) -> int:
    if world is None:
        return 1
    return storage.select_dme_clients(db, {"world": world}).scalar_one()


def _admit(db: Session, request: Request, channel: Channel, data: Application) -> Reply:
    if data.malformed:
        return Reply(close=True)
    world, app = data.world, data.app
    if data.server_only:
        world = None  # Medius 1.08 MGCL server, without a game client slot.
    session, access = data.key, data.access
    account = authenticate(db, app, session, access)
    if account is None:
        return Reply(close=True)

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
            return Reply(close=True)
        clients = storage.select_dme_clients_admit(db, params).all()
        used = {c.player_id for c in clients}
        old = next((c for c in clients if c.accountid == account), None)
        slot = next(
            (i for i in range(10) if i not in used), old.player_id if old else -1
        )
        if slot < 0:
            return Reply(close=True)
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
    return Reply(
        details=dict(
            slot=slot, count=count, ip=request.client_ip, player=world is not None
        ),
        deliveries=deliveries,
    )


def _deliver(
    db: Session,
    client: RowMapping,
    kind: str,
    payload: bytes,
    subscription: str,
    *,
    destinations: list[int] | None = None,
    udp_port: int | None = None,
) -> list[Delivery]:
    peers = storage.select_dme_clients_deliver(
        db,
        {
            "world": client["world_id"],
            "source": client["player_id"],
            "flag": subscription,
        },
    ).mappings()
    source = RelaySource(
        player_id=client["player_id"],
        peer_ip=client["peer_ip"] if kind in ("joined", "left") else "",
    )
    deliveries = []
    for peer in recipients(
        peers, client["player_id"], lambda row: row["player_id"], destinations
    ):
        if udp_port is not None:
            if peer["udp_ip"]:
                deliveries.append(
                    Delivery(
                        host=peer["udp_ip"],
                        port=peer["udp_port"],
                        source_port=udp_port,
                        event=kind,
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
                    event=kind,
                    source=source,
                    body=payload,
                )
            )
    return deliveries


def _notify(db: Session, client: RowMapping, joined: bool) -> list[Delivery]:
    return _deliver(db, client, "joined" if joined else "left", b"", "membership")


def _relay(
    db: Session,
    client: RowMapping,
    kind: str,
    packet: Application,
    udp_port: int | None = None,
) -> list[Delivery]:
    """Route to the selected recipients. Always replace the source id."""
    if client["world_id"] is None or not client["ready"]:
        return []
    if kind not in ("Broadcast", "Unicast", "Multicast") or packet.malformed:
        return []
    subscription = kind.lower()
    destinations = None if kind == "Broadcast" else packet.destinations or []
    if kind == "Unicast" and len(destinations) != 1:
        return []
    payload = packet.content
    if len(payload) > 8190:
        return []
    return _deliver(
        db,
        client,
        "message",
        payload,
        subscription,
        destinations=destinations,
        udp_port=udp_port,
    )


def _bind(db: Session, request: Request, data: Application) -> dict | None:
    if data.malformed:
        return None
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
        return None
    return dict(
        slot=slot,
        count=_count(db, world),
        ip=request.client_ip,
        port=request.client_port,
    )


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

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        channel = load(db, request, "dme")
        if not channel.established:
            return Reply(close=True)
        params = {"id": channel.connection_id}
        client = storage.select_dme_clients_handle(db, params).mappings().first()
        if (
            not client
            or authenticate(db, channel.app_id, channel.session_key, channel.access_key)
            != client["accountid"]
        ):
            return _close(db, channel)

        return self.execute(db, request, channel, client, request.application)

    def execute(
        self,
        db: Session,
        request: fnt.RequestBase,
        ch: Channel,
        client: RowMapping,
        payload: Application,
    ) -> Reply:
        raise NotImplementedError


def _game_session(ch: Channel) -> Reply:
    return Reply(
        details=dict(outcome="ok", session=ch.session_key, access=ch.access_key)
    )


def _close(db: Session, channel: Channel) -> Reply:
    client = (
        storage.delete_dme_clients_close(db, {"id": channel.connection_id})
        .mappings()
        .first()
    )
    channel.drop(db)
    result = Reply(close=True)
    if client and client["ready"] and client["world_id"] is not None:
        result.deliveries = _notify(db, client, False)
    return result


def _ready(
    db: Session, channel: Channel, client: RowMapping, kind: str, data: Application
) -> Reply:
    params = {"id": channel.connection_id}
    result = Reply()
    if (
        kind in ("Ready", "ReadyTcp", "ReadyRequire")
        and client["world_id"] is not None
        and not client["ready"]
    ):
        storage.update_dme_clients_handle(db, params)
        result.deliveries = _notify(db, client, True)
    if kind in ("Ready", "ReadyRequire") and client["world_id"] is not None:
        version = runtime_options.get("UNISPY_DME_SERVER_VERSION", "2.10.0009")
        result.details = dict(count=_count(db, client["world_id"]), version=version)
    elif kind in ("SetReceiveFlag", "ReadyTcp"):
        subscription = data.subscriptions
        storage.update_dme_clients_4(db, {**params, "flag": subscription})
        if kind == "ReadyTcp":
            result.details = dict(ready=True)
    return result


class ConnectHandler(ServiceHandler):
    _request: req.ConnectRequest
    _result: api.ConnectResult
    response: res.ConnectResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        ch = load(db, request, "dme")
        ch.save(db)
        return api.Reply(client_index=ch.client_index, count=ch.count)


class DisconnectHandler(ServiceHandler):
    _request: req.DisconnectRequest
    _result: api.DisconnectResult
    response: res.DisconnectResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        ch = load(db, request, "dme")
        return _close(db, ch)


class KeepAliveHandler(ServiceHandler):
    _request: req.KeepAliveRequest
    _result: api.KeepAliveResult
    response: res.KeepAliveResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        load(db, request, "dme")
        return Reply()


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
    ) -> Reply:
        return Reply()


class AdmitServerHandler(ServiceHandler):
    _request: req.AdmitServerRequest
    _result: api.AdmitServerResult
    response: res.AdmitServerResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        ch = load(db, request, "dme")
        if ch.established:
            return _close(db, ch)
        return _admit(db, request, ch, request.application)


class AdmitPlayerHandler(ServiceHandler):
    _request: req.AdmitPlayerRequest
    _result: api.AdmitPlayerResult
    response: res.AdmitPlayerResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        ch = load(db, request, "dme")
        if ch.established:
            return _close(db, ch)
        return _admit(db, request, ch, request.application)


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
    ) -> Reply:
        return _ready(db, ch, client, request.operation, payload)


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
    ) -> Reply:
        return _ready(db, ch, client, request.operation, payload)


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
    ) -> Reply:
        return _ready(db, ch, client, request.operation, payload)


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
    ) -> Reply:
        return _ready(db, ch, client, request.operation, payload)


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
    ) -> Reply:
        return Reply(deliveries=_relay(db, client, request.operation, payload))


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
    ) -> Reply:
        return Reply(deliveries=_relay(db, client, request.operation, payload))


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
    ) -> Reply:
        return Reply(deliveries=_relay(db, client, request.operation, payload))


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
    ) -> Reply:
        if not payload.malformed:
            storage.update_dme_clients_mgcl(db, {"cid": ch.connection_id})
        return Reply()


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
    ) -> Reply:
        if payload.malformed:
            return Reply()
        app = payload.app
        if app > 0 and app != ch.app_id:
            return Reply(details=dict(outcome="rejected"))
        storage.update_dme_clients_2(db, {"cid": ch.connection_id})
        return _game_session(ch)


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
    ) -> Reply:
        if payload.malformed:
            return Reply()
        storage.update_dme_clients_3(db, {"cid": ch.connection_id})
        return _game_session(ch)


class AddressProbeHandler(ServiceHandler):
    _request: req.AddressProbeRequest
    _result: api.AddressProbeResult
    response: res.AddressProbeResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        if ":" in request.client_ip:
            return Reply()
        return Reply(details=dict(ip=request.client_ip, port=request.client_port))


class BindAddressHandler(ServiceHandler):
    _request: req.BindAddressRequest
    _result: api.BindAddressResult
    response: res.BindAddressResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        if ":" in request.client_ip:
            return Reply()
        return Reply(details=_bind(db, request, request.application))


class EchoDatagramHandler(ServiceHandler):
    _request: req.EchoDatagramRequest
    _result: api.EchoDatagramResult
    response: res.EchoDatagramResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        return Reply()


class BroadcastDatagramHandler(ServiceHandler):
    _request: req.BroadcastDatagramRequest
    _result: api.BroadcastDatagramResult
    response: res.BroadcastDatagramResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        source = (
            storage.select_dme_clients_udp(
                db, {"ip": request.client_ip, "port": request.client_port}
            )
            .mappings()
            .first()
        )
        if not source:
            return Reply()
        return Reply(
            deliveries=_relay(
                db,
                source,
                request.operation.removesuffix("Datagram"),
                request.application,
                request.server_port,
            )
        )


class UnicastDatagramHandler(ServiceHandler):
    _request: req.UnicastDatagramRequest
    _result: api.UnicastDatagramResult
    response: res.UnicastDatagramResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        source = (
            storage.select_dme_clients_udp(
                db, {"ip": request.client_ip, "port": request.client_port}
            )
            .mappings()
            .first()
        )
        if not source:
            return Reply()
        return Reply(
            deliveries=_relay(
                db,
                source,
                request.operation.removesuffix("Datagram"),
                request.application,
                request.server_port,
            )
        )


class MulticastDatagramHandler(ServiceHandler):
    _request: req.MulticastDatagramRequest
    _result: api.MulticastDatagramResult
    response: res.MulticastDatagramResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        source = (
            storage.select_dme_clients_udp(
                db, {"ip": request.client_ip, "port": request.client_port}
            )
            .mappings()
            .first()
        )
        if not source:
            return Reply()
        return Reply(
            deliveries=_relay(
                db,
                source,
                request.operation.removesuffix("Datagram"),
                request.application,
                request.server_port,
            )
        )
