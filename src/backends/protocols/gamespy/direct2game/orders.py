"""Quote and fulfill catalog items. No remote payment or license generation."""

import json
from copy import deepcopy
from datetime import datetime
from uuid import uuid4
from xml.etree import ElementTree as ET

import sqlalchemy as sa
from sqlalchemy import RowMapping
from sqlalchemy.orm import Session

from backends.library.database.protocols.gamespy import GamespyDirect2gameOrders

from . import data as storage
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
        online = storage.select_direct2game_stores(db, {"game": game})
        return 1 if online else 42
    row = storage.select_direct2game_accounts(
        db, {"actor": actor, "game": game, "account": account}
    ).first()
    if row is None:
        return 42
    return row.status_code if row.active else 60


def _items(db: Session, game: int, ids: list[int]) -> dict[int, RowMapping]:
    rows = storage.select_direct2game_items(db, {"game": game, "ids": ids}).mappings()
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
    date = storage.insert_direct2game_orders(
        db,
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
            for row in storage.select_direct2game_entitlements(db, params)
        }
        downloads: dict[int, list[Order]] = {}
        for row in storage.select_direct2game_downloads(db, params):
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
    storage.update_direct2game_orders(
        db,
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
        storage.select_direct2game_orders_place(
            db, {"actor": actor, "game": game, "root": root, "order": json.dumps(order)}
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
    query = (
        sa.select(
            GamespyDirect2gameOrders.root_order_id,
            GamespyDirect2gameOrders.profile_id,
            GamespyDirect2gameOrders.game_id,
            GamespyDirect2gameOrders.quoted_at,
            GamespyDirect2gameOrders.quote,
            GamespyDirect2gameOrders.quote_status,
            GamespyDirect2gameOrders.line_status,
            GamespyDirect2gameOrders.purchase,
            GamespyDirect2gameOrders.purchased_at,
            GamespyDirect2gameOrders.purchase_status,
            GamespyDirect2gameOrders.owned_ids,
        )
        .select_from(GamespyDirect2gameOrders)
        .where(
            sa.and_(
                (GamespyDirect2gameOrders.root_order_id == sa.bindparam("root")),
                (GamespyDirect2gameOrders.profile_id == sa.bindparam("actor")),
                (GamespyDirect2gameOrders.game_id == sa.bindparam("game")),
                GamespyDirect2gameOrders.purchase_status.is_not(None),
            )
        )
        .with_for_update()
    )
    row = storage.query_placed(db, query, params).mappings().first()
    if not row:
        return False
    if refresh and row["purchase_status"] == 61:
        _fulfill(db, row)
        row = storage.query_placed_placed(db, query, params).mappings().one()
    _receipt(data, row)
    return True


def history(db: Session, actor: int, game: int, token: str, data: ET.Element) -> None:
    rows = (
        storage.select_direct2game_orders_history(
            db, {"actor": actor, "game": game, "token": token}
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
