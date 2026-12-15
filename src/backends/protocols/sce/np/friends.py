"""Mutually accepted contacts and notifications for connected NP users."""

import struct

from sqlalchemy import text
from sqlalchemy.orm import Session

from core.contracts.gateway import Delivery, Response
from core.contracts.sce.np import MAX_PAYLOAD, Result, notification, string


def presence(db: Session, uid: int, name: str, online: bool, out: Response) -> bytes:
    contacts = db.execute(
        text("""
        SELECT a.npid,s.connection_id,mine.blocked AS outgoing,theirs.blocked AS incoming
        FROM (SELECT recipient AS id FROM sce.np_relationships WHERE sender=:uid
              UNION SELECT sender FROM sce.np_relationships WHERE recipient=:uid) contacts
        JOIN sce.np_accounts a ON a.user_id=contacts.id
        LEFT JOIN sce.np_relationships mine ON (mine.sender,mine.recipient)=(:uid,contacts.id)
        LEFT JOIN sce.np_relationships theirs ON (theirs.sender,theirs.recipient)=(contacts.id,:uid)
        LEFT JOIN sce.np_sessions s ON s.user_id=contacts.id AND s.expires_at>now()
        ORDER BY contacts.id
    """),
        {"uid": uid},
    )
    groups: list[list[bytes]] = [[], [], [], []]
    for row in contacts:
        contact = string(row.npid)
        if row.outgoing:
            groups[3].append(contact)
        elif row.incoming:
            continue
        elif row.outgoing is not None and row.incoming is not None:
            groups[0].append(contact + bytes([bool(row.connection_id)]))
            if row.connection_id:
                out.deliveries.append(
                    Delivery(
                        connection_id=row.connection_id,
                        body=notification(10, name, online),
                    )
                )
        elif row.outgoing is not None:
            groups[1].append(contact)
        else:
            groups[2].append(contact)
    return b"".join(struct.pack("<I", len(g)) + b"".join(g) for g in groups)


def logout(db: Session, connection_id: str) -> Response:
    out = Response()
    user = db.execute(
        text("""
        DELETE FROM sce.np_sessions s USING sce.np_accounts a
        WHERE a.user_id=s.user_id AND s.connection_id=:cid RETURNING s.user_id,a.npid
    """),
        {"cid": connection_id},
    ).first()
    if user:
        presence(db, user.user_id, user.npid, False, out)
    return out


def _fits(db: Session, uid: int, peer: int) -> bool:
    # Reserve space for each pending offer to become a full friendship.
    row = db.execute(
        text("""
        SELECT count(*) AS total,
            coalesce(sum(octet_length(a.npid)+2),0)+(
               SELECT octet_length(online_name)+octet_length(avatar_url)+27
               FROM sce.np_accounts WHERE user_id=:uid
            ) AS used
        FROM sce.np_accounts a JOIN (
            SELECT sender AS id FROM sce.np_relationships WHERE recipient=:uid
            UNION SELECT recipient FROM sce.np_relationships WHERE sender=:uid
            UNION SELECT CAST(:peer AS bigint)
        ) contacts ON contacts.id=a.user_id
    """),
        {"uid": uid, "peer": peer},
    ).one()
    return row.used <= MAX_PAYLOAD and row.total <= 4096


def change(
    db: Session, uid: int, owner: str, cmd: int, name: str, out: Response
) -> bytes:
    owners = db.execute(
        text("""
        SELECT a.user_id,a.npid,s.connection_id FROM sce.np_accounts a
        LEFT JOIN sce.np_sessions s ON s.user_id=a.user_id AND s.expires_at>now()
        WHERE a.user_id=:uid OR lower(a.npid)=lower(:name)
        ORDER BY a.user_id FOR UPDATE OF a
    """),
        {"uid": uid, "name": name},
    ).all()
    if len(owners) != 2:
        return bytes(
            [
                Result.INVALID_INPUT
                if name.lower() == owner.lower()
                else Result.NOT_FOUND
            ]
        )
    target = next(row for row in owners if row.user_id != uid)
    pair = {"uid": uid, "peer": target.user_id}
    state = {
        row.sender: row.blocked
        for row in db.execute(
            text("""
        SELECT sender,blocked FROM sce.np_relationships
        WHERE (sender,recipient) IN ((:uid,:peer),(:peer,:uid))
    """),
            pair,
        )
    }
    if cmd == 7:
        db.execute(
            text(
                "DELETE FROM sce.np_relationships WHERE sender=:uid AND recipient=:peer AND blocked"
            ),
            pair,
        )
        return b"\0"
    if cmd == 4 and any(state.values()):
        return bytes([Result.BLOCKED])
    if cmd == 4 and uid in state:
        return bytes([Result.ALREADY_FRIEND])
    if cmd in (4, 6) and not (
        _fits(db, uid, target.user_id) and _fits(db, target.user_id, uid)
    ):
        return bytes([Result.INVALID_INPUT])
    if cmd in (5, 6):
        deleted = db.execute(
            text("""
            DELETE FROM sce.np_relationships WHERE (sender,recipient) IN ((:uid,:peer),(:peer,:uid)) AND NOT blocked
            RETURNING sender
        """),
            pair,
        ).first()
        if cmd == 6:
            db.execute(
                text(
                    "INSERT INTO sce.np_relationships VALUES (:uid,:peer,true) ON CONFLICT DO NOTHING"
                ),
                pair,
            )
        if not deleted:
            return bytes([Result.OK if cmd == 6 else Result.NOT_FOUND])
        event = 9
    else:
        db.execute(
            text("INSERT INTO sce.np_relationships VALUES (:uid,:peer,false)"), pair
        )
        event = 8 if target.user_id in state else 7
    if event != 7:
        out.body = notification(event, target.npid, bool(target.connection_id))
    if target.connection_id:
        out.deliveries.append(
            Delivery(
                connection_id=target.connection_id,
                body=notification(event, owner, True),
            )
        )
    return b"\0"
