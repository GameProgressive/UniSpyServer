"""Scoped catalog reads and downloads for fulfilled orders."""

from sqlalchemy.orm import Session

from core.contracts.gamespy.direct2game_requests import Direct2GameCommand

from . import data as storage
from .wire import add as append_record
from .wire import collection, fields, money, pairs, time_string

FREE_ACCOUNT = 2147483647


def browse(
    db: Session, action: str, request: Direct2GameCommand, game: int, data: dict
) -> None:
    if request.version is None:
        raise ValueError
    scope = {
        "game": game,
        "version": request.version,
        "region": request.region,
        "token": request.access_token,
    }
    store = storage.select_direct2game_stores_browse(db, scope).first()
    if action == "GetStoreAvailability":
        fields(data, storestatusid=store.status_id if store else 100)
        return
    if action == "GetStoreExtensionData":
        pairs(data, "extensiondata", store.extensions if store else {})
        return
    item, category = request.item_id, request.category
    if (action == "GetItemDetails" and item is None) or (
        action == "GetItemsByCategory" and category is None
    ):
        raise ValueError
    items = storage.select_direct2game_items_browse(
        db, {**scope, "item": item, "category": category}
    ).all()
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


def accounts(db: Session, actor: int, game: int, valid_only: bool, data: dict) -> None:
    rows = storage.select_direct2game_accounts_accounts(
        db, {"game": game, "actor": actor, "valid": valid_only}
    ).all()
    free = bool(storage.select_direct2game_stores_accounts(db, {"game": game}))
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


def download(db: Session, actor: int, game: int, file_id: int, data: dict) -> None:
    row = storage.select_direct2game_downloads_download(
        db, {"game": game, "actor": actor, "file": file_id}
    ).first()
    info = append_record(data, "downloadinfo")
    fields(
        append_record(info, "status"),
        code=1 if row else 220,
        message="Success" if row else "File not owned by user",
    )
    fields(info, url=row.url if row else "")
    pairs(info, "urlrequestheader", row.headers if row else {})


def activation(db: Session, actor: int, game: int, package: int, data: dict) -> bool:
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
    data: dict,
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
            append_record(listing, "download"),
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
