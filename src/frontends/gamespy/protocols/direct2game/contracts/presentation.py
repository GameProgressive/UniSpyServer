"""Render the commerce SDK's nested lists and typed amounts on the device."""

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

type Order = dict[str, Any]


def money(amount: int) -> str:
    return f"{'-' if amount < 0 else ''}{abs(amount) // 100}.{abs(amount) % 100:02}"


def time_string(date: datetime) -> str:
    return date.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def fields(parent: dict, **values: object) -> None:
    parent.update(values)


def add(parent: dict, name: str) -> dict:
    item = {}
    if name in parent:
        previous = parent[name]
        if not isinstance(previous, list):
            previous = parent[name] = [previous]
        previous.append(item)
    else:
        parent[name] = item
    return item


def collection(parent: dict, name: str, count: int) -> dict:
    node = add(parent, name)
    fields(node, count=count)
    return node


def pairs(parent: dict, name: str, values: dict[str, str]) -> None:
    listing = collection(parent, name + "list", len(values))
    for key, value in sorted(values.items()):
        fields(add(listing, name), key=key, value=value)


append_record = add
_CODES = {
    "ok": 1,
    "missing_item": 23,
    "price_changed": 31,
    "missing_account": 42,
    "failed": 60,
    "pending": 61,
    "insufficient_funds": 63,
    "invalid_items": 100,
}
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


def _validation(parent: dict, code: int, *, line: bool = False) -> None:
    prefix = "orderitem" if line else "order"
    fields(
        append_record(parent, prefix + "validation"),
        isvalid=str(code in (1, 61)).lower(),
        message=_MESSAGES[code],
        **{prefix + "statuscode": code},
    )


def _render(
    parent: dict,
    order: Order,
    root: str,
    date: datetime,
    status: int,
    lines: list[int],
    *,
    purchased: bool,
) -> None:
    node = append_record(parent, "orderpurchase" if purchased else "ordertotal")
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
    parent: dict, items: list[Order], lines: list[int], *, purchased: bool
) -> None:
    tag = "orderitempurchase" if purchased else "orderitemtotal"
    listing = collection(parent, tag + "s", len(items))
    for item, code in zip(items, lines, strict=True):
        node = append_record(listing, tag)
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
                fields(append_record(keys, "license"), licensekey=key, licensename=name)
            downloads = item.get("downloads", [])
            files = collection(node, "downloads", len(downloads))
            for download in downloads:
                fields(
                    append_record(files, "download"),
                    **{
                        name: str(download[name]).removesuffix(".0")
                        if name == "version"
                        else download[name]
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


STORE_CODES = {"available": 10, "maintenance": 20, "retired": 50, "not_launched": 100}


def present(source: dict) -> dict:
    if "activation_code" in source:
        return {
            "itemid": source["item_id"],
            "activationcode": source["activation_code"],
        }
    if "availability" in source:
        return {"storestatusid": STORE_CODES[source["availability"]]}
    data = {}
    if "items" in source:
        items = [SimpleNamespace(**row) for row in source["items"]]
        for row in items:
            row.release_date = datetime.fromtimestamp(row.release_date, UTC)
        _catalog(data, items)
    elif "cards" in source:
        rows = [SimpleNamespace(**row) for row in source["cards"]]
        for row in rows:
            row.expires_at = datetime.fromtimestamp(row.expires_at, UTC)
        _accounts(data, rows, source["free"])
    elif "extensions" in source:
        pairs(data, "extensiondata", source["extensions"])
    elif "owned" in source:
        row = SimpleNamespace(**source) if source["owned"] else None
        _download(data, row)
    elif "changes" in source:
        _updates(data, source["changes"])
    elif "receipts" in source:
        rows = source["receipts"]
        parent = (
            collection(data, "orderpurchases", len(rows))
            if source.get("history")
            else data
        )
        for entry in rows:
            _render(
                parent,
                entry["order"],
                entry["root"],
                datetime.fromtimestamp(entry["timestamp"], UTC),
                _CODES[entry["status"]],
                [_CODES[line] for line in entry["lines"]],
                purchased=entry["purchased"],
            )
    else:
        return source
    return data


def _catalog(data, items):
    listing = collection(data, "catalogitemlist", len(items))
    for row in items:
        entry = append_record(listing, "catalogitem")
        fields(
            entry,
            itemid=row.item_id,
            externalid=row.external_id,
            name=row.name,
            price=money(row.price_cents),
            tax=money(row.tax_cents),
            culturecode=row.culture_code,
            currencycode=row.currency_code,
            releasedate=time_string(row.release_date),
            filesizebytessum=row.file_size_bytes,
            publisher=row.publisher,
            developer=row.developer,
            summary=row.summary,
        )
        categories = collection(entry, "categorylist", len(row.categories))
        for name in row.categories:
            fields(append_record(categories, "category"), name=name)
        images = collection(entry, "imagelist", len(row.images))
        for url in row.images:
            fields(append_record(images, "image"), url=url)
        pairs(entry, "extensiondata", row.extensions)


def _accounts(data, rows, free):
    FREE_ACCOUNT = 2147483647
    listing = collection(data, "creditcardlist", len(rows) + int(free))

    def add(account: int, expires: str, name: str, default: bool) -> None:
        # The SDK switches to a plural tag after the first element.
        item = append_record(
            listing, "creditcard" if len(listing) == 1 else "creditcards"
        )
        fields(
            item,
            accountid=account,
            lastfournumbers=0,
            expirationdate=expires,
            accounttype=name,
            isdefault=str(default).lower(),
        )

    for row in rows:
        add(row.account_id, time_string(row.expires_at), row.label, row.is_default)
    if free:
        add(
            FREE_ACCOUNT,
            "2038-01-19T03:14:07Z",
            "Free content (no charge)",
            not any(row.is_default and row.usable for row in rows),
        )


def _download(data, row):
    info = append_record(data, "downloadinfo")
    fields(
        append_record(info, "status"),
        code=1 if row else 220,
        message="Success" if row else "File not owned by user",
    )
    fields(info, url=row.url if row else "")
    pairs(info, "urlrequestheader", row.headers if row else {})


def _updates(data, changes):
    listing = collection(data, "downloaditemupdates", len(changes))
    codes = {"added": 10, "updated": 20, "removed": 30}
    for change in changes:
        fields(
            append_record(listing, "download"),
            itemid=change["item_id"],
            downloadurlid=change["download_url_id"],
            changetype=codes[change["change"]],
            fileid=change.get("file_id", 0),
            sequence=change.get("sequence", 0),
            name=change.get("name", ""),
            assettype=change.get("asset_type", ""),
            version=str(change["version"]).removesuffix(".0"),
            requirementlevelcode=change.get("requirement", "OPTIONAL"),
        )
