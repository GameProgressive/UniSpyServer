"""Scoped catalog reads and downloads for fulfilled orders."""

from xml.etree import ElementTree as ET

from sqlalchemy.orm import Session

from . import data as storage
from .wire import child, collection, field, fields, money, number, pairs, time_string

FREE_ACCOUNT = 2147483647


def browse(
    db: Session, action: str, request: ET.Element, game: int, data: ET.Element
) -> None:
    scope = {
        "game": game,
        "version": number(request, "version"),
        "region": field(request, "region", ""),
        "token": field(request, "accesstoken", ""),
    }
    store = storage.select_direct2game_stores_browse(db, scope).first()
    if action == "GetStoreAvailability":
        fields(data, storestatusid=store.status_id if store else 100)
        return
    if action == "GetStoreExtensionData":
        pairs(data, "extensiondata", store.extensions if store else {})
        return
    item = number(request, "itemid") if action == "GetItemDetails" else None
    category = (
        field(child(request, "category"), "name")
        if action == "GetItemsByCategory"
        else None
    )
    items = storage.select_direct2game_items_browse(
        db, {**scope, "item": item, "category": category}
    ).all()
    listing = collection(data, "catalogitemlist", len(items))
    for row in items:
        entry = ET.SubElement(listing, "catalogitem")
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
            fields(ET.SubElement(categories, "category"), name=name)
        images = collection(entry, "imagelist", len(row.images))
        for url in row.images:
            fields(ET.SubElement(images, "image"), url=url)
        pairs(entry, "extensiondata", row.extensions)


def accounts(
    db: Session, actor: int, game: int, valid_only: bool, data: ET.Element
) -> None:
    rows = storage.select_direct2game_accounts_accounts(
        db, {"game": game, "actor": actor, "valid": valid_only}
    ).all()
    free = bool(storage.select_direct2game_stores_accounts(db, {"game": game}))
    listing = collection(data, "creditcardlist", len(rows) + int(free))

    def add(account: int, expires: str, name: str, default: bool) -> None:
        # The SDK switches to a plural tag after the first element.
        item = ET.SubElement(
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


def download(
    db: Session, actor: int, game: int, file_id: int, data: ET.Element
) -> None:
    row = storage.select_direct2game_downloads_download(
        db, {"game": game, "actor": actor, "file": file_id}
    ).first()
    info = ET.SubElement(data, "downloadinfo")
    fields(
        ET.SubElement(info, "status"),
        code=1 if row else 220,
        message="Success" if row else "File not owned by user",
    )
    fields(info, url=row.url if row else "")
    pairs(info, "urlrequestheader", row.headers if row else {})


def activation(
    db: Session, actor: int, game: int, package: int, data: ET.Element
) -> bool:
    row = storage.select_direct2game_items_activation(
        db, {"game": game, "actor": actor, "package": package}
    ).first()
    if row:
        fields(data, itemid=row.item_id, activationcode=row.activation_code)
    return bool(row)


def updates(
    db: Session,
    actor: int,
    game: int,
    required: bool,
    versions: dict[tuple[int, int], float],
    data: ET.Element,
) -> None:
    rows = storage.select_direct2game_downloads_updates(
        db, {"game": game, "actor": actor}
    )
    changes = []
    for row in rows:
        previous = versions.pop((row.item_id, row.download_url_id), None)
        if required and row.requirement == "OPTIONAL":
            continue
        if previous is not None and previous >= row.version:
            continue
        changes.append(
            (
                row.item_id,
                row.download_url_id,
                10 if previous is None else 20,
                row.file_id,
                row.sequence,
                row.name,
                row.asset_type,
                row.version,
                row.requirement,
            )
        )
    for (item_id, url_id), version in sorted(versions.items()):
        changes.append((item_id, url_id, 30, 0, 0, "", "", version, "OPTIONAL"))
    listing = collection(data, "downloaditemupdates", len(changes))
    for (
        item_id,
        url_id,
        change,
        file_id,
        sequence,
        name,
        asset,
        version,
        level,
    ) in changes:
        fields(
            ET.SubElement(listing, "download"),
            itemid=item_id,
            downloadurlid=url_id,
            changetype=change,
            fileid=file_id,
            sequence=sequence,
            name=name,
            assettype=asset,
            version=str(version).removesuffix(".0"),
            requirementlevelcode=level,
        )
