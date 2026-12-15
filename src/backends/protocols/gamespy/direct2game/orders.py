"""Quote and fulfill catalog items. No remote payment or license generation."""

import json
from copy import deepcopy
from datetime import datetime
from uuid import uuid4
from xml.etree import ElementTree as ET

from sqlalchemy import RowMapping, text
from sqlalchemy.orm import Session

from .catalog import FREE_ACCOUNT
from .wire import Order, checked, collection, fields, money, time_string

_MESSAGES = {
    1: "Success",
    23: "Catalog item does not exist",
    31: "Catalog pricing changed",
    42: "Billing account not found",
    60: "Billing failed",
    61: "Billing pending",
    63: "Insufficient funds",
    100: "One or more order items are invalid",
}


def _account_status(db: Session, actor: int, game: int, account: int) -> int:
    if account == FREE_ACCOUNT:
        online = db.scalar(
            text("""
            SELECT 1 FROM gamespy.direct2game_stores
            WHERE game_id=:game AND status_id=10 LIMIT 1 FOR SHARE
        """),
            {"game": game},
        )
        return 1 if online else 42
    row = db.execute(
        text("""
        SELECT valid AND expires_at>now() AS active,status_code
        FROM gamespy.direct2game_accounts
        WHERE profile_id=:actor AND game_id=:game AND account_id=:account FOR SHARE
    """),
        {"actor": actor, "game": game, "account": account},
    ).first()
    if row is None:
        return 42
    return row.status_code if row.active else 60


def _items(db: Session, game: int, ids: list[int]) -> dict[int, RowMapping]:
    rows = db.execute(
        text("""
        SELECT i.*,s.status_id FROM gamespy.direct2game_items i
        JOIN gamespy.direct2game_stores s USING(game_id,version,region,access_token)
        WHERE i.game_id=:game AND i.item_id=ANY(:ids)
        ORDER BY i.item_id FOR SHARE
    """),
        {"game": game, "ids": ids},
    ).mappings()
    return {row["item_id"]: row for row in rows}


def _line(item: RowMapping, quantity: int) -> Order:
    subtotal = checked(item["price_cents"] * quantity)
    return {
        "itemid": item["item_id"],
        "name": item["name"],
        "externalid": item["external_id"],
        "price": item["price_cents"],
        "tax": item["tax_cents"],
        "quantity": quantity,
        "subtotal": subtotal,
        "total": checked(subtotal + checked(item["tax_cents"] * quantity)),
    }


def quote(db: Session, actor: int, game: int, order: Order, data: ET.Element) -> None:
    catalog = _items(db, game, [line["itemid"] for line in order["items"]])
    subtotal = tax = 0
    statuses = []
    for line in order["items"]:
        item = catalog.get(line["itemid"])
        if not item or item["status_id"] != 10:
            statuses.append(23)
            line["subtotal"] = checked(line["price"] * line["quantity"])
            line["total"] = checked(
                line["subtotal"] + checked(line["tax"] * line["quantity"])
            )
            continue
        changed = (
            item["price_cents"] != line["price"] or item["tax_cents"] != line["tax"]
        )
        statuses.append(31 if changed else 1)
        line.update(_line(item, line["quantity"]))
        subtotal = checked(subtotal + line["subtotal"])
        tax = checked(tax + checked(line["tax"] * line["quantity"]))
    status = (
        100
        if any(code != 1 for code in statuses)
        else _account_status(db, actor, game, order["accountid"])
    )
    order.update(subtotal=subtotal, tax=tax, total=checked(subtotal + tax))
    root = str(uuid4())
    date = db.execute(
        text("""
        INSERT INTO gamespy.direct2game_orders(root_order_id,profile_id,game_id,quote,quote_status,line_status)
        VALUES(:root,:actor,:game,CAST(:quote AS jsonb),:status,:lines) RETURNING quoted_at
    """),
        {
            "root": root,
            "actor": actor,
            "game": game,
            "quote": json.dumps(order),
            "status": status,
            "lines": statuses,
        },
    ).scalar_one()
    _render(data, order, root, date, status, statuses, purchased=False)


def _attach(db: Session, actor: int, game: int, order: Order) -> list[int] | None:
    """Authorize the whole bundle before copying any license or download into a receipt."""
    owned = []
    pending = order["items"]
    for depth in range(17):
        if not pending:
            return owned
        if len(pending) + len(owned) > 1024:
            return None
        ids = [item["itemid"] for item in pending]
        catalog = _items(db, game, ids)
        params = {"actor": actor, "game": game, "ids": ids}
        grants = {
            row.item_id: row
            for row in db.execute(
                text("""
            SELECT * FROM gamespy.direct2game_entitlements
            WHERE profile_id=:actor AND game_id=:game AND item_id=ANY(:ids)
            ORDER BY item_id FOR SHARE
        """),
                params,
            )
        }
        downloads: dict[int, list[Order]] = {}
        for row in db.execute(
            text("""
            SELECT item_id,download_url_id,file_id,sequence,asset_type,version,name
            FROM gamespy.direct2game_downloads WHERE game_id=:game AND item_id=ANY(:ids)
            ORDER BY item_id,sequence,download_url_id FOR SHARE
        """),
            params,
        ):
            downloads.setdefault(row.item_id, []).append(
                {
                    "downloadurlid": row.download_url_id,
                    "fileid": row.file_id,
                    "sequence": row.sequence,
                    "assettype": row.asset_type,
                    "version": str(row.version).removesuffix(".0"),
                    "name": row.name,
                }
            )
        children = []
        for item in pending:
            item_id = item["itemid"]
            current = catalog.get(item_id)
            if not current or current["status_id"] != 10 or item_id in owned:
                return None
            if depth == 0:
                if item != _line(current, item["quantity"]):
                    return None
                if (current["culture_code"], current["currency_code"]) != (
                    order["culturecode"],
                    order["currencycode"],
                ):
                    return None
            else:
                item.update(_line(current, 1))
            grant = grants.get(item_id)
            if grant is not None:
                if not grant.enabled or grant.quantity < item["quantity"]:
                    return None
            elif depth == 0 and (item["price"] or item["tax"]):
                return None
            item["licenses"] = grant.licenses if grant else {}
            item["downloads"] = downloads.get(item_id, [])
            item["children"] = (
                [{"itemid": value} for value in grant.included_items] if grant else []
            )
            children.extend(item["children"])
            owned.append(item_id)
        pending = children
    return None if pending else owned


def _fulfill(db: Session, row: RowMapping) -> None:
    if row["purchase_status"] not in (None, 61):
        return
    order = row["quote"]
    actor, game = row["profile_id"], row["game_id"]
    status = row["quote_status"]
    owned = []
    if status in (1, 61):
        status = _account_status(db, actor, game, order["accountid"])
        if status == 1:
            receipt = deepcopy(order)
            ids = _attach(db, actor, game, receipt)
            if ids:
                order = receipt
                owned = ids
            else:
                status = 60
    db.execute(
        text("""
        UPDATE gamespy.direct2game_orders
        SET purchased_at=coalesce(purchased_at,now()),purchase=CAST(:receipt AS jsonb),
            purchase_status=:status,owned_ids=:owned WHERE root_order_id=:root
    """),
        {
            "receipt": json.dumps(order),
            "status": status,
            "owned": owned,
            "root": row["root_order_id"],
        },
    )


def place(
    db: Session, actor: int, game: int, root: str, order: Order, data: ET.Element
) -> bool:
    # An SDK retry can omit rootorderid. The original line order, names and all
    # monetary values must still match before choosing a quote to lock.
    row = (
        db.execute(
            text("""
        SELECT * FROM gamespy.direct2game_orders
        WHERE profile_id=:actor AND game_id=:game AND quote=CAST(:order AS jsonb)
          AND (:root='' OR root_order_id=:root)
          AND (purchase_status IS NOT NULL OR quoted_at>now()-interval '30 minutes')
        ORDER BY CASE WHEN purchase_status IN (1,61) THEN 2
                      WHEN purchase_status IS NULL THEN 1 ELSE 0 END DESC,
                 quoted_at DESC,root_order_id DESC LIMIT 1 FOR UPDATE
    """),
            {"actor": actor, "game": game, "root": root, "order": json.dumps(order)},
        )
        .mappings()
        .first()
    )
    if not row:
        return False
    if row["purchase_status"] is None:
        _fulfill(db, row)
    return placed(db, actor, game, row["root_order_id"], data, refresh=False)


def placed(
    db: Session,
    actor: int,
    game: int,
    root: str,
    data: ET.Element,
    *,
    refresh: bool = True,
) -> bool:
    params = {"root": root, "actor": actor, "game": game}
    query = text("""
        SELECT * FROM gamespy.direct2game_orders WHERE root_order_id=:root
        AND profile_id=:actor AND game_id=:game AND purchase_status IS NOT NULL FOR UPDATE
    """)
    row = db.execute(query, params).mappings().first()
    if not row:
        return False
    if refresh and row["purchase_status"] == 61:
        _fulfill(db, row)
        row = db.execute(query, params).mappings().one()
    _receipt(data, row)
    return True


def history(db: Session, actor: int, game: int, token: str, data: ET.Element) -> None:
    rows = (
        db.execute(
            text("""
        SELECT * FROM gamespy.direct2game_orders
        WHERE profile_id=:actor AND game_id=:game AND purchased_at IS NOT NULL
          AND EXISTS(SELECT FROM gamespy.direct2game_stores WHERE game_id=:game AND access_token=:token)
        ORDER BY purchased_at,root_order_id
    """),
            {"actor": actor, "game": game, "token": token},
        )
        .mappings()
        .all()
    )
    listing = collection(data, "orderpurchases", len(rows))
    for row in rows:
        _receipt(listing, row)


def _receipt(parent: ET.Element, row: RowMapping) -> None:
    _render(
        parent,
        row["purchase"],
        row["root_order_id"],
        row["purchased_at"],
        row["purchase_status"],
        row["line_status"],
        purchased=True,
    )


def _validation(parent: ET.Element, code: int, *, line: bool = False) -> None:
    prefix = "orderitem" if line else "order"
    fields(
        ET.SubElement(parent, prefix + "validation"),
        isvalid=str(code in (1, 61)).lower(),
        message=_MESSAGES[code],
        **{prefix + "statuscode": code},
    )


def _render(
    parent: ET.Element,
    order: Order,
    root: str,
    date: datetime,
    status: int,
    lines: list[int],
    *,
    purchased: bool,
) -> None:
    node = ET.SubElement(parent, "orderpurchase" if purchased else "ordertotal")
    fields(
        node,
        accountid=order["accountid"],
        culturecode=order["culturecode"],
        currencycode=order["currencycode"],
        subtotal=money(order["subtotal"]),
        tax=money(order["tax"]),
        total=money(order["total"]),
        rootorderid=root,
    )
    _validation(node, status)
    fields(node, **{"datepurchased" if purchased else "datequoted": time_string(date)})
    _render_items(node, order["items"], lines, purchased=purchased)


def _render_items(
    parent: ET.Element, items: list[Order], lines: list[int], *, purchased: bool
) -> None:
    tag = "orderitempurchase" if purchased else "orderitemtotal"
    listing = collection(parent, tag + "s", len(items))
    for item, code in zip(items, lines, strict=True):
        node = ET.SubElement(listing, tag)
        fields(
            node,
            itemid=item["itemid"],
            externalid=item["externalid"],
            name=item["name"],
            price=money(item["price"]),
            tax=money(item["tax"]),
            quantity=item["quantity"],
            subtotal=money(item["subtotal"]),
            total=money(item["total"]),
        )
        _validation(node, code, line=True)
        if purchased:
            licenses = item.get("licenses", {})
            keys = collection(node, "licenses", len(licenses))
            for name, key in sorted(licenses.items()):
                fields(ET.SubElement(keys, "license"), licensekey=key, licensename=name)
            downloads = item.get("downloads", [])
            files = collection(node, "downloads", len(downloads))
            for download in downloads:
                fields(
                    ET.SubElement(files, "download"),
                    **{
                        name: download[name]
                        for name in (
                            "downloadurlid",
                            "fileid",
                            "sequence",
                            "assettype",
                            "version",
                            "name",
                        )
                    },
                )
            nested = item.get("children", [])
            _render_items(node, nested, [1] * len(nested), purchased=True)
