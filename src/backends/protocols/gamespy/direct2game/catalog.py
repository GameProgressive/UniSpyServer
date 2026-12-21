"""Scoped catalog reads and downloads for fulfilled orders."""

from sqlalchemy.orm import Session

from core.contracts.gamespy.direct2game_requests import Direct2GameCommand

from . import data as storage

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
        data.update(availability=store.availability if store else "not_launched")
        return
    if action == "GetStoreExtensionData":
        data["extensions"] = store.extensions if store else {}
        return
    item, category = request.item_id, request.category
    if (action == "GetItemDetails" and item is None) or (
        action == "GetItemsByCategory" and category is None
    ):
        raise ValueError
    items = storage.select_direct2game_items_browse(
        db, {**scope, "item": item, "category": category}
    ).all()
    data["items"] = [
        dict(
            item_id=row.item_id,
            external_id=row.external_id,
            name=row.name,
            price_cents=row.price_cents,
            tax_cents=row.tax_cents,
            culture_code=row.culture_code,
            currency_code=row.currency_code,
            release_date=row.release_date.timestamp(),
            file_size_bytes=row.file_size_bytes,
            publisher=row.publisher,
            developer=row.developer,
            summary=row.summary,
            categories=row.categories,
            images=row.images,
            extensions=row.extensions,
        )
        for row in items
    ]


def accounts(db: Session, actor: int, game: int, valid_only: bool, data: dict) -> None:
    rows = storage.select_direct2game_accounts_accounts(
        db, {"game": game, "actor": actor, "valid": valid_only}
    ).all()
    free = bool(storage.select_direct2game_stores_accounts(db, {"game": game}))
    data.update(
        cards=[
            dict(
                account_id=row.account_id,
                expires_at=row.expires_at.timestamp(),
                label=row.label,
                is_default=row.is_default,
                usable=row.usable,
            )
            for row in rows
        ],
        free=free,
    )


def download(db: Session, actor: int, game: int, file_id: int, data: dict) -> None:
    row = storage.select_direct2game_downloads_download(
        db, {"game": game, "actor": actor, "file": file_id}
    ).first()
    data.update(
        owned=bool(row), url=row.url if row else "", headers=row.headers if row else {}
    )


def activation(db: Session, actor: int, game: int, package: int, data: dict) -> bool:
    row = storage.select_direct2game_items_activation(
        db, {"game": game, "actor": actor, "package": package}
    ).first()
    if row:
        data.update(item_id=row.item_id, activation_code=row.activation_code)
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
            {
                "item_id": row.item_id,
                "download_url_id": row.download_url_id,
                "change": "added" if previous is None else "updated",
                "file_id": row.file_id,
                "sequence": row.sequence,
                "name": row.name,
                "asset_type": row.asset_type,
                "version": row.version,
                "requirement": row.requirement,
            }
        )
    for (item_id, url_id), version in sorted(versions.items()):
        changes.append(
            {
                "item_id": item_id,
                "download_url_id": url_id,
                "change": "removed",
                "version": version,
            }
        )
    data["changes"] = changes
