"""DME connection admission, SCE-RT relay, MGCL and NAT address probes."""

import os
from ipaddress import IPv4Address
from struct import pack, unpack_from

from sqlalchemy import RowMapping, text
from sqlalchemy.orm import Session

from backends.protocols.sce.medius import (
    Channel,
    authenticate,
    load,
    load_by_id,
    token_hash,
)
from core.contracts.gateway import Delivery, Request, Response
from core.contracts.sce.medius import cstr, fixed, frame
from core.contracts.sce.mls import address, net_info


def _count(db: Session, world: int | None) -> int:
    if world is None:
        return 1
    return db.execute(
        text("SELECT count(*) FROM sce.dme_clients WHERE world_id=:world"),
        {"world": world},
    ).scalar_one()


def _admit(
    db: Session, request: Request, channel: Channel, kind: int, data: bytes
) -> Response:
    if kind not in (0, 0x15) or len(data) not in (106, 107):
        return Response(close=True)
    world, app = unpack_from("<3xHI" if len(data) == 107 else "<II", data)
    if kind == 0 and len(data) == 107:
        world = None  # Medius 1.08 MGCL server, without a game client slot.
    session, access = cstr(data[-34:-17]), cstr(data[-17:])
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
        allowed = db.execute(
            text("""
            SELECT 1 FROM sce.mls_game_worlds w
            WHERE world_id=:world AND app_id=:app AND status<>3
            AND (host_accountid=:account OR EXISTS (
                SELECT 1 FROM sce.mls_game_world_players
                WHERE world_id=w.world_id AND accountid=:account))
            FOR UPDATE
        """),
            params,
        ).scalar()
        if not allowed:
            return Response(close=True)
        clients = db.execute(
            text(
                "SELECT player_id,accountid,connection_id FROM sce.dme_clients WHERE world_id=:world"
            ),
            params,
        ).all()
        used = {c.player_id for c in clients}
        old = next((c for c in clients if c.accountid == account), None)
        slot = next(
            (i for i in range(10) if i not in used), old.player_id if old else -1
        )
        if slot < 0:
            return Response(close=True)
        if old:
            db.execute(
                text("DELETE FROM sce.dme_clients WHERE connection_id=:old"),
                {"old": old.connection_id},
            )
            deliveries.append(Delivery(connection_id=old.connection_id, close=True))
    db.execute(
        text("""
        INSERT INTO sce.dme_clients(connection_id,accountid,world_id,app_id,player_id,peer_ip,ready,token_hash)
        VALUES(:connection,:account,:world,:app,:slot,:ip,:ready,:token)
    """),
        {**params, "slot": slot, "ready": world is None, "token": token_hash(access)},
    )
    channel.account_id, channel.app_id = account, app
    channel.session_key, channel.access_key = session, access
    channel.established = True
    channel.save(db)
    count = _count(db, world)
    accept = pack("<BBBHH", 1, 8, 16, slot, count) + fixed(request.client_ip, 16)
    if channel.encrypted:
        body = channel.encode(0x14, channel.game_key, peer=True)
    else:
        body = frame(0x14, bytes(64)) + frame(0x13, bytes(64))
    body += channel.encode(7, accept, peer=True)
    if world is not None:
        body += channel.encode(0x18, address("DME_UDP", 10079), peer=True)
    else:
        body += channel.encode(0x1A, pack("<H", count), peer=True)
    return Response(body=body, deliveries=deliveries)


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
    peers = db.execute(
        text("""
        SELECT connection_id,player_id,udp_ip,udp_port FROM sce.dme_clients
        WHERE world_id=:world AND ready AND token_hash IN (SELECT token_hash FROM sce.mas_sessions WHERE expires_at>extract(epoch FROM now())) AND player_id<>:source AND (recv_flag & :flag)<>0
    """),
        {"world": client["world_id"], "source": client["player_id"], "flag": flag},
    ).mappings()
    deliveries = []
    for peer in peers:
        if not (1 << peer["player_id"]) & mask:
            continue
        if udp_port is not None:
            if peer["udp_ip"]:
                deliveries.append(
                    Delivery(
                        host=peer["udp_ip"],
                        port=peer["udp_port"],
                        source_port=udp_port,
                        body=frame(kind, payload),
                    )
                )
            continue
        target = load_by_id(db, peer["connection_id"], "dme")
        if target:
            deliveries.append(
                Delivery(
                    connection_id=target.connection_id,
                    body=target.encode(kind, payload),
                )
            )
    return deliveries


def _notify(db: Session, client: RowMapping, joined: bool) -> list[Delivery]:
    data = pack("<H", client["player_id"]) + fixed(client["peer_ip"], 16)
    return _deliver(
        db, client, 8 if joined else 9, data + (bytes(64) if joined else b""), 8
    )


def _relay(
    db: Session,
    client: RowMapping,
    kind: int,
    payload: bytes,
    udp_port: int | None = None,
) -> list[Delivery]:
    """Broadcast, single recipient or bit list. Always replace the source id."""
    if client["world_id"] is None or not client["ready"]:
        return []
    if kind == 2:
        flag, mask = 1, -1
    elif kind == 3 and len(payload) >= 2:
        target = unpack_from("<H", payload)[0]
        if target >= 10:
            return []
        flag, mask, payload = 4, 1 << target, payload[2:]
    elif kind == 4 and payload and len(payload) > payload[0]:
        end = payload[0] + 1
        flag, mask, payload = 2, int.from_bytes(payload[1:end], "little"), payload[end:]
    else:
        return []
    if len(payload) > 8190:
        return []
    return _deliver(
        db,
        client,
        3,
        pack("<H", client["player_id"]) + payload,
        flag,
        mask=mask,
        udp_port=udp_port,
    )


def _bind(db: Session, request: Request, data: bytes, ip: bytes) -> bytes:
    if len(data) < 17:
        return b""
    world, app, slot = unpack_from("<3xHI6xH", data)
    params = {
        "ip": request.client_ip,
        "port": request.client_port,
        "world": world,
        "app": app,
        "slot": slot,
    }
    # An endpoint must be unambiguous across worlds. Accept retransmissions
    # from the same endpoint, but don't let another UDP sender steal a binding.
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:endpoint, 0))"),
        {"endpoint": f"dme:{request.client_ip}:{request.client_port}"},
    )
    bound = db.execute(
        text("""
        UPDATE sce.dme_clients c SET udp_ip=:ip,udp_port=:port
        WHERE world_id=:world AND app_id=:app AND player_id=:slot AND peer_ip=:ip
          AND (udp_ip IS NULL OR (udp_ip=:ip AND udp_port=:port))
          AND NOT EXISTS (SELECT FROM sce.dme_clients d WHERE d.udp_ip=:ip AND d.udp_port=:port
                          AND d.connection_id<>c.connection_id)
        RETURNING 1
    """),
        params,
    ).scalar()
    if not bound:
        return b""
    return frame(
        0x19,
        pack("<BBBHH4sH", 1, 8, 16, slot, _count(db, world), ip, request.client_port),
    )


def _udp(db: Session, request: Request) -> Response:
    data = request.body
    if ":" in request.client_ip:
        return Response()
    ip = IPv4Address(request.client_ip).packed
    if request.path == "/nat":
        if len(data) == 4 and data[-1] != 0xD4:
            return Response(body=ip + pack(">H", request.client_port))
        return Response()

    # Validate the complete datagram before permitting any binding or relay.
    frames = []
    pos = 0
    while pos < len(data):
        if len(data) - pos < 3 or data[pos] & 128 or len(frames) >= 64:
            return Response()
        size = unpack_from("<H", data, pos + 1)[0]
        end = pos + 3 + size
        if size > 8192 or end > len(data):
            return Response()
        frames.append((data[pos], data[pos + 3 : end]))
        pos = end
    result = Response()
    for kind, payload in frames:
        if kind == 5:
            result.body += frame(5, payload)
        elif kind == 0x16:
            result.body += _bind(db, request, payload, ip)
        elif kind in (2, 3, 4):
            source = (
                db.execute(
                    text(
                        "SELECT * FROM sce.dme_clients c WHERE udp_ip=:ip AND udp_port=:port AND EXISTS (SELECT FROM sce.mas_sessions s WHERE s.token_hash=c.token_hash AND s.expires_at>extract(epoch FROM now()))"
                    ),
                    {"ip": request.client_ip, "port": request.client_port},
                )
                .mappings()
                .first()
            )
            if source:
                result.deliveries.extend(
                    _relay(db, source, kind, payload, request.server_port)
                )
    return result


def _mgcl(db: Session, channel: Channel, payload: bytes) -> bytes:
    if len(payload) < 2:
        return b""
    code = unpack_from("<H", payload)[0]
    params = {"cid": channel.connection_id}
    if code == 0x0503 and len(payload) >= 23:
        db.execute(
            text("""UPDATE sce.dme_clients SET server_session=false,server_authenticated=false
            WHERE connection_id=:cid"""),
            params,
        )
    if (code == 0x0303 and len(payload) >= 58) or (
        code == 0x0103 and len(payload) >= 78
    ):
        if code == 0x0303:
            app = unpack_from("<i", payload, 30)[0]
            if app > 0 and app != channel.app_id:
                return channel.encode(
                    10, pack("<H", 0x0403) + payload[2:23] + pack("<i158x", -13)
                )
            db.execute(
                text(
                    "UPDATE sce.dme_clients SET server_session=true WHERE connection_id=:cid"
                ),
                params,
            )
        else:
            db.execute(
                text(
                    "UPDATE sce.dme_clients SET server_authenticated=true WHERE connection_id=:cid"
                ),
                params,
            )
        info = net_info("DME", 0, channel.session_key, channel.access_key)
        return channel.encode(
            10, pack("<H", code + 0x100) + payload[2:23] + bytes(6) + info
        )
    return b""


def _close(db: Session, channel: Channel) -> Response:
    client = (
        db.execute(
            text("DELETE FROM sce.dme_clients WHERE connection_id=:id RETURNING *"),
            {"id": channel.connection_id},
        )
        .mappings()
        .first()
    )
    channel.drop(db)
    result = Response(close=True)
    if client and client["ready"] and client["world_id"] is not None:
        result.deliveries = _notify(db, client, False)
    return result


def handle(db: Session, request: Request) -> Response:
    if request.method == "UDP":
        return _udp(db, request)
    channel = load(db, request, "dme")
    if request.method == "CLOSE":
        return _close(db, channel)
    if request.method == "OPEN":
        channel.save(db)
        return Response()
    try:
        answer = channel.handshake(request)
        if answer is not None:
            channel.save(db)
            return Response(body=answer)
        kind, data = channel.decode(request.body)
    except ValueError:
        return _close(db, channel)
    if not channel.established:
        return _admit(db, request, channel, kind, data)
    if kind in (1, 0x20):
        return _close(db, channel)
    params = {"id": channel.connection_id}
    client = (
        db.execute(
            text("SELECT * FROM sce.dme_clients WHERE connection_id=:id FOR UPDATE"),
            params,
        )
        .mappings()
        .first()
    )
    if (
        not client
        or authenticate(db, channel.app_id, channel.session_key, channel.access_key)
        != client["accountid"]
    ):
        return _close(db, channel)
    result = Response()
    if (
        kind in (0x17, 0x21, 0x23)
        and client["world_id"] is not None
        and not client["ready"]
    ):
        db.execute(
            text("UPDATE sce.dme_clients SET ready=true WHERE connection_id=:id"),
            params,
        )
        result.deliveries = _notify(db, client, True)
    if kind in (0x17, 0x23) and client["world_id"] is not None:
        version = os.getenv("UNISPY_DME_SERVER_VERSION", "2.10.0009")
        result.body = channel.encode(
            0x1A, pack("<H", _count(db, client["world_id"]))
        ) + channel.encode(10, bytes(2) + fixed(version, 16))
    elif kind in (0x0D, 0x21):
        offset = int(kind == 0x21)
        flag = data[offset] if len(data) > offset else 0
        db.execute(
            text("UPDATE sce.dme_clients SET recv_flag=:flag WHERE connection_id=:id"),
            {**params, "flag": flag},
        )
        if kind == 0x21:
            result.body = channel.encode(0x26, pack("<BI", 4, 0)) + channel.encode(
                0x18, address("DME_UDP", 10079)
            )
    elif kind == 5:
        result.body = channel.encode(5, data)
    elif kind == 0x0B:
        result.body = _mgcl(db, channel, data)
    elif kind in (2, 3, 4):
        result.deliveries = _relay(db, client, kind, data)
    return result
