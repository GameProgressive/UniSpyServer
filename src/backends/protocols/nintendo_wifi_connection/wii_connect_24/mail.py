"""WiiConnect24 mail protocol. Only local, registered Wii recipients are queued."""

import json
import re

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session, aliased

import core.contracts.nintendo_wifi_connection.wii_connect_24_requests as fnt
from backends.library.database.protocols.nintendo_wifi_connection import (
    DwcWc24Accounts,
    DwcWc24Mail,
)
from core.contracts.nintendo_wifi_connection.wii_connect_24_results import (
    WiiConnect24Result,
)
from core.contracts.nintendo_wifi_connection.mail import Letter
from core.settings import runtime_options

MAX_MAIL = 203776
MLID = re.compile(r"w[0-9]{16}")
CGI = {"account": 310, "check": 320, "send": 330, "receive": 340, "delete": 350}


def _response(
    code: int = 100, msg: str = "Success.", status: int = 200, /, **fields: object
) -> WiiConnect24Result:
    return WiiConnect24Result(
        status=status,
        mail_fields={
            "cd": str(code),
            "msg": msg,
            **{k: str(v) for k, v in fields.items()},
        },
        headers={"content-type": "text/plain;charset=utf-8", "server": "WiiConnect24"},
    )


def _account(
    db: Session, passwd: str, check: str, mlid: str, envelope: str
) -> WiiConnect24Result:
    if not MLID.fullmatch(mlid):
        return _response(610, "Invalid Wii Friend Code.")
    if not passwd or not envelope or not check:
        return _response(310, "Invalid account credentials.")
    inserted = db.scalar(
        pg.insert(DwcWc24Accounts)
        .values(
            {
                "mlid": sa.bindparam("id"),
                "account_grant": sa.bindparam("pw"),
                "grant_envelope": sa.bindparam("envelope"),
                "mlchkid_hash": sa.bindparam("check"),
            }
        )
        .on_conflict_do_nothing(index_elements=["mlid"])
        .returning(DwcWc24Accounts.mlid)
        .execution_options(dml_strategy="orm"),
        {"id": mlid, "pw": passwd, "check": check, "envelope": envelope},
    )
    if not inserted:
        return _response(211, "Duplicate registration.")
    return _response(mlid=mlid)


def _check(db: Session, check: str, interval: str) -> WiiConnect24Result:
    if not check:
        return _response(320, "Unable to parse parameters.")
    mlid = db.scalar(
        sa.select(DwcWc24Accounts.mlid)
        .select_from(DwcWc24Accounts)
        .where(
            sa.and_(
                (DwcWc24Accounts.mlchkid_hash == sa.bindparam("check")),
                sa.not_(DwcWc24Accounts.disabled),
            )
        ),
        {"check": check},
    )
    if not mlid:
        return _response(321, "User not found.")
    num, latest = db.execute(
        sa.select(sa.func.count(), sa.func.max(DwcWc24Mail.id))
        .select_from(DwcWc24Mail)
        .where(DwcWc24Mail.recipient_mlid == sa.bindparam("id")),
        {"id": mlid},
    ).one()
    return WiiConnect24Result(
        mail_check=(mlid, num, latest or 0, interval),
        headers={"content-type": "text/plain;charset=utf-8", "server": "WiiConnect24"},
    )


def store(db: Session, sender: str, letter: Letter) -> int:
    if not letter.valid or not 0 < len(letter.body) <= MAX_MAIL:
        return -1
    metadata, recipients, body = letter.metadata, letter.recipients, letter.body
    if not recipients:
        return 0
    mid = metadata.get("message-id", metadata.get("messageid", "")).strip("<>")
    saved = db.scalars(
        pg.insert(DwcWc24Mail)
        .from_select(
            ["sender_mlid", "recipient_mlid", "message_id", "metadata", "body"],
            sa.select(
                sa.bindparam("sender"),
                DwcWc24Accounts.mlid,
                sa.bindparam("mid"),
                sa.cast(sa.type_coerce(sa.bindparam("metadata"), sa.Text), pg.JSONB),
                sa.bindparam("body"),
            )
            .select_from(DwcWc24Accounts)
            .where(
                sa.and_(
                    (DwcWc24Accounts.mlid == sa.any_(sa.bindparam("ids"))),
                    sa.not_(DwcWc24Accounts.disabled),
                )
            )
            .order_by(DwcWc24Accounts.mlid),
            include_defaults=False,
        )
        .on_conflict_do_nothing()
        .returning(DwcWc24Mail.id)
        .execution_options(dml_strategy="orm"),
        {
            "sender": sender,
            "ids": recipients,
            "mid": mid if mid and mid.isascii() else None,
            "metadata": json.dumps(metadata),
            "body": body,
        },
    )
    return len(saved.all())


def _receive(db: Session, mlid: str, limit: int) -> WiiConnect24Result:
    total = db.scalar(
        sa.select(sa.func.count())
        .select_from(DwcWc24Mail)
        .where(DwcWc24Mail.recipient_mlid == sa.bindparam("id")),
        {"id": mlid},
    )
    # Do not advance the delivery window until the recipient acknowledges
    # the previous batch. Clients delete a count, not individual message IDs.
    wc24_mail_alias = aliased(DwcWc24Mail, name="wc24_mail")
    rows = db.execute(
        sa.select(DwcWc24Mail.id, DwcWc24Mail.body)
        .select_from(DwcWc24Mail)
        .where(
            sa.and_(
                (DwcWc24Mail.recipient_mlid == sa.bindparam("id")),
                (
                    DwcWc24Mail.delivered_at.is_not(None)
                    == sa.select(sa.literal(1))
                    .select_from(wc24_mail_alias)
                    .where(
                        sa.and_(
                            (wc24_mail_alias.recipient_mlid == sa.bindparam("id")),
                            wc24_mail_alias.delivered_at.is_not(None),
                        )
                    )
                    .exists()
                ),
            )
        )
        .order_by(DwcWc24Mail.id)
        .limit(sa.literal(64))
        .with_for_update(),
        {"id": mlid},
    )
    messages: dict[int, bytes] = {}
    size = 0
    for ident, data in rows:
        if size + len(data) > limit:
            break
        messages[ident] = bytes(data)
        size += len(data)
    if messages:
        db.execute(
            sa.update(DwcWc24Mail)
            .values({"delivered_at": sa.func.now()})
            .where(DwcWc24Mail.id == sa.any_(sa.bindparam("p_ids")))
            .execution_options(synchronize_session=False),
            {f"p_{k}": v for k, v in {"ids": list(messages)}.items()},
        )
    return WiiConnect24Result(delivery=(list(messages.values()), size, total or 0))


def dispatch(
    db: Session, request: fnt.WiiConnect24Request, action: str
) -> WiiConnect24Result:
    fields = request.fields
    messages = request.messages
    if fields is None:
        return _response(CGI[action], "Unable to parse parameters.", 400)
    mlid = fields.get("mlid", "")
    if request.envelope_lookup:
        envelope = db.scalar(
            sa.select(DwcWc24Accounts.grant_envelope).where(
                DwcWc24Accounts.mlid == mlid, sa.not_(DwcWc24Accounts.disabled)
            )
        )
        return WiiConnect24Result(grant_envelope=envelope or "")
    if action == "account":
        return _account(
            db,
            fields.get("passwd", ""),
            fields.get("mlchkid", ""),
            mlid,
            request.grant_envelope,
        )
    if action == "check":
        interval = runtime_options.get(
            "UNISPY_WIICONNECT24_MAIL_INTERVAL_MINUTES", "10"
        )
        if (
            not re.fullmatch(r"[0-9]{1,10}", interval)
            or not 0 < int(interval) <= 0xFFFFFFFF
        ):
            return WiiConnect24Result(status=503)
        response = _check(db, fields.get("mlchkid", ""), interval)
        for span in ("mail-download", "mail-check", "download"):
            response.headers[f"x-wii-{span}-span"] = interval
        return response
    passwd = fields.get("passwd", "")
    # Serialize receive/replay/delete against the same mailbox.
    valid = (
        MLID.fullmatch(mlid)
        and passwd
        and db.scalar(
            sa.select(DwcWc24Accounts.mlid)
            .select_from(DwcWc24Accounts)
            .where(
                sa.and_(
                    (DwcWc24Accounts.mlid == sa.bindparam("id")),
                    (DwcWc24Accounts.account_grant == sa.bindparam("pw")),
                    sa.not_(DwcWc24Accounts.disabled),
                )
            )
            .with_for_update(key_share=True),
            {"id": mlid, "pw": passwd},
        )
    )
    if not valid:
        return _response(CGI[action] + 1, "Authentication failed.")
    if action == "send":
        stored = 0
        codes = {}
        for body in messages:
            ident = body.ident
            count = store(db, mlid, body)
            codes[f"cd{ident}"] = 330 if count < 0 else 100
            stored += max(0, count)
        return _response(mailnum=stored, **codes)
    if action == "receive":
        raw = fields.get("maxsize", "")
        limit = int(raw) if re.fullmatch(r"[0-9]{1,19}", raw) else MAX_MAIL
        return _receive(db, mlid, min(MAX_MAIL, max(1, limit)))
    raw = fields.get("delnum", "")
    limit = int(raw) if re.fullmatch(r"[0-9]{1,19}", raw) else 0
    wc24_mail_alias = aliased(DwcWc24Mail, name="wc24_mail")
    deleted = db.scalars(
        sa.delete(DwcWc24Mail)
        .where(
            DwcWc24Mail.id.in_(
                sa.select(wc24_mail_alias.id)
                .select_from(wc24_mail_alias)
                .where(
                    sa.and_(
                        (wc24_mail_alias.recipient_mlid == sa.bindparam("id")),
                        wc24_mail_alias.delivered_at.is_not(None),
                    )
                )
                .order_by(wc24_mail_alias.id)
                .limit(sa.bindparam("limit"))
            )
        )
        .returning(DwcWc24Mail.id)
        .execution_options(synchronize_session=False),
        {"id": mlid, "limit": min(64, limit)},
    )
    return _response(deletenum=len(deleted.all()))
