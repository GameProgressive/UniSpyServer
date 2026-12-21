"""Quote and fulfill catalog items. No remote payment or license generation."""

import json
from copy import deepcopy
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy import RowMapping
from sqlalchemy.orm import Session

from backends.library.database.protocols.gamespy import GamespyDirect2gameOrders

from . import data as storage
from .catalog import FREE_ACCOUNT
from .wire import Order, checked


def _receipt_data(parent, order, root, date, status, lines, *, purchased):
    parent.setdefault("receipts", []).append(
        dict(
            order=order,
            root=root,
            timestamp=date.timestamp(),
            status=status,
            lines=lines,
            purchased=purchased,
        )
    )


def _account_status(db: Session, actor: int, game: int, account: int) -> str:
    if account == FREE_ACCOUNT:
        online = storage.select_direct2game_stores(db, {"game": game})
        return "ok" if online else "missing_account"
    row = storage.select_direct2game_accounts(
        db, {"actor": actor, "game": game, "account": account}
    ).first()
    if row is None:
        return "missing_account"
    return row.status_code if row.active else "failed"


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


def quote(db: Session, actor: int, game: int, order: Order, data: dict) -> None:
    catalog = _items(db, game, [line["itemid"] for line in order["items"]])
    subtotal = tax = 0
    statuses = []
    for line in order["items"]:
        item = catalog.get(line["itemid"])
        if not item or item["availability"] != "available":
            statuses.append("missing_item")
            line["subtotal"] = checked(line["price"] * line["quantity"])
            line["total"] = checked(
                line["subtotal"] + checked(line["tax"] * line["quantity"])
            )
            continue
        changed = (
            item["price_cents"] != line["price"] or item["tax_cents"] != line["tax"]
        )
        statuses.append("price_changed" if changed else "ok")
        line.update(_line(item, line["quantity"]))
        subtotal = checked(subtotal + line["subtotal"])
        tax = checked(tax + checked(line["tax"] * line["quantity"]))
    status = (
        "invalid_items"
        if any(code != "ok" for code in statuses)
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
    _receipt_data(data, order, root, date, status, statuses, purchased=False)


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
                    "version": row.version,
                    "name": row.name,
                }
            )
        children = []
        for item in pending:
            item_id = item["itemid"]
            current = catalog.get(item_id)
            if (
                not current
                or current["availability"] != "available"
                or item_id in owned
            ):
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
    if row["purchase_status"] not in (None, "pending"):
        return
    order = row["quote"]
    actor, game = row["profile_id"], row["game_id"]
    status = row["quote_status"]
    owned = []
    if status in ("ok", "pending"):
        status = _account_status(db, actor, game, order["accountid"])
        if status == "ok":
            receipt = deepcopy(order)
            ids = _attach(db, actor, game, receipt)
            if ids:
                order = receipt
                owned = ids
            else:
                status = "failed"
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
    db: Session, actor: int, game: int, root: str, order: Order, data: dict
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
    data: dict,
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
    if refresh and row["purchase_status"] == "pending":
        _fulfill(db, row)
        row = storage.query_placed_placed(db, query, params).mappings().one()
    _receipt(data, row)
    return True


def history(db: Session, actor: int, game: int, token: str, data: dict) -> None:
    rows = (
        storage.select_direct2game_orders_history(
            db, {"actor": actor, "game": game, "token": token}
        )
        .mappings()
        .all()
    )
    data.update(history=True, receipts=[])
    for row in rows:
        _receipt(data, row)


def _receipt(parent: dict, row: RowMapping) -> None:
    _receipt_data(
        parent,
        row["purchase"],
        row["root_order_id"],
        row["purchased_at"],
        row["purchase_status"],
        row["line_status"],
        purchased=True,
    )
