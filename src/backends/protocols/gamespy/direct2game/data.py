import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.gamespy import Games
from backends.library.database.protocols.gamespy import (
    GamespyDirect2gameAccounts,
    GamespyDirect2gameDownloads,
    GamespyDirect2gameEntitlements,
    GamespyDirect2gameItems,
    GamespyDirect2gameOrders,
    GamespyDirect2gameOwned,
    GamespyDirect2gameStores,
)


def select_direct2game_orders(db: Session, params):
    return db.execute(
        sa.select(Games.game_id, Games.game_name)
        .select_from(
            sa.join(
                GamespyDirect2gameOrders,
                Games,
                GamespyDirect2gameOrders.game_id == Games.game_id,
            )
        )
        .where(
            sa.and_(
                (GamespyDirect2gameOrders.root_order_id == sa.bindparam("root")),
                (GamespyDirect2gameOrders.profile_id == sa.bindparam("actor")),
                GamespyDirect2gameOrders.purchased_at.is_not(None),
                sa.not_(Games.disabled),
            )
        ),
        params,
    )


def select_direct2game_stores(db: Session, params):
    return db.scalar(
        sa.select(sa.literal(1))
        .select_from(GamespyDirect2gameStores)
        .where(
            sa.and_(
                (GamespyDirect2gameStores.game_id == sa.bindparam("game")),
                (GamespyDirect2gameStores.availability == sa.literal("available")),
            )
        )
        .limit(sa.literal(1))
        .with_for_update(read=True),
        params,
    )


def select_direct2game_accounts(db: Session, params):
    return db.execute(
        sa.select(
            sa.and_(
                GamespyDirect2gameAccounts.valid,
                (GamespyDirect2gameAccounts.expires_at > sa.func.now()),
            ).label("active"),
            GamespyDirect2gameAccounts.status_code,
        )
        .select_from(GamespyDirect2gameAccounts)
        .where(
            sa.and_(
                (GamespyDirect2gameAccounts.profile_id == sa.bindparam("actor")),
                (GamespyDirect2gameAccounts.game_id == sa.bindparam("game")),
                (GamespyDirect2gameAccounts.account_id == sa.bindparam("account")),
            )
        )
        .with_for_update(read=True),
        params,
    )


def select_direct2game_items(db: Session, params):
    return db.execute(
        sa.select(
            GamespyDirect2gameItems.game_id,
            GamespyDirect2gameItems.version,
            GamespyDirect2gameItems.region,
            GamespyDirect2gameItems.access_token,
            GamespyDirect2gameItems.item_id,
            GamespyDirect2gameItems.external_id,
            GamespyDirect2gameItems.name,
            GamespyDirect2gameItems.price_cents,
            GamespyDirect2gameItems.tax_cents,
            GamespyDirect2gameItems.culture_code,
            GamespyDirect2gameItems.currency_code,
            GamespyDirect2gameItems.release_date,
            GamespyDirect2gameItems.file_size_bytes,
            GamespyDirect2gameItems.publisher,
            GamespyDirect2gameItems.developer,
            GamespyDirect2gameItems.summary,
            GamespyDirect2gameItems.package_id,
            GamespyDirect2gameItems.categories,
            GamespyDirect2gameItems.images,
            GamespyDirect2gameItems.extensions,
            GamespyDirect2gameStores.availability,
        )
        .select_from(
            sa.join(
                GamespyDirect2gameItems,
                GamespyDirect2gameStores,
                sa.and_(
                    GamespyDirect2gameItems.game_id == GamespyDirect2gameStores.game_id,
                    GamespyDirect2gameItems.version == GamespyDirect2gameStores.version,
                    GamespyDirect2gameItems.region == GamespyDirect2gameStores.region,
                    GamespyDirect2gameItems.access_token
                    == GamespyDirect2gameStores.access_token,
                ),
            )
        )
        .where(
            sa.and_(
                (GamespyDirect2gameItems.game_id == sa.bindparam("game")),
                (GamespyDirect2gameItems.item_id == sa.any_(sa.bindparam("ids"))),
            )
        )
        .order_by(GamespyDirect2gameItems.item_id)
        .with_for_update(read=True),
        params,
    )


def insert_direct2game_orders(db: Session, params):
    return db.execute(
        pg.insert(GamespyDirect2gameOrders)
        .values(
            {
                "root_order_id": sa.bindparam("root"),
                "profile_id": sa.bindparam("actor"),
                "game_id": sa.bindparam("game"),
                "quote": sa.cast(
                    sa.type_coerce(sa.bindparam("quote"), sa.Text), pg.JSONB
                ),
                "quote_status": sa.bindparam("status"),
                "line_status": sa.bindparam("lines"),
            }
        )
        .returning(GamespyDirect2gameOrders.quoted_at)
        .execution_options(dml_strategy="orm"),
        params,
    )


def select_direct2game_downloads(db: Session, params):
    return db.execute(
        sa.select(
            GamespyDirect2gameDownloads.item_id,
            GamespyDirect2gameDownloads.download_url_id,
            GamespyDirect2gameDownloads.file_id,
            GamespyDirect2gameDownloads.sequence,
            GamespyDirect2gameDownloads.asset_type,
            GamespyDirect2gameDownloads.version,
            GamespyDirect2gameDownloads.name,
        )
        .select_from(GamespyDirect2gameDownloads)
        .where(
            sa.and_(
                (GamespyDirect2gameDownloads.game_id == sa.bindparam("game")),
                (GamespyDirect2gameDownloads.item_id == sa.any_(sa.bindparam("ids"))),
            )
        )
        .order_by(
            GamespyDirect2gameDownloads.item_id,
            GamespyDirect2gameDownloads.sequence,
            GamespyDirect2gameDownloads.download_url_id,
        )
        .with_for_update(read=True),
        params,
    )


def select_direct2game_entitlements(db: Session, params):
    return db.execute(
        sa.select(
            GamespyDirect2gameEntitlements.profile_id,
            GamespyDirect2gameEntitlements.game_id,
            GamespyDirect2gameEntitlements.item_id,
            GamespyDirect2gameEntitlements.quantity,
            GamespyDirect2gameEntitlements.enabled,
            GamespyDirect2gameEntitlements.licenses,
            GamespyDirect2gameEntitlements.included_items,
            GamespyDirect2gameEntitlements.activation_code,
        )
        .select_from(GamespyDirect2gameEntitlements)
        .where(
            sa.and_(
                (GamespyDirect2gameEntitlements.profile_id == sa.bindparam("actor")),
                (GamespyDirect2gameEntitlements.game_id == sa.bindparam("game")),
                (
                    GamespyDirect2gameEntitlements.item_id
                    == sa.any_(sa.bindparam("ids"))
                ),
            )
        )
        .order_by(GamespyDirect2gameEntitlements.item_id)
        .with_for_update(read=True),
        params,
    )


def update_direct2game_orders(db: Session, params):
    return db.execute(
        sa.update(GamespyDirect2gameOrders)
        .values(
            {
                "purchased_at": sa.func.coalesce(
                    GamespyDirect2gameOrders.purchased_at, sa.func.now()
                ),
                "purchase": sa.cast(
                    sa.type_coerce(params["receipt"], sa.Text),
                    pg.JSONB,
                ),
                "purchase_status": params["status"],
                "owned_ids": params["owned"],
            }
        )
        .where(GamespyDirect2gameOrders.root_order_id == params["root"])
        .execution_options(synchronize_session=False)
    )


def select_direct2game_orders_place(db: Session, params):
    return db.execute(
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
                (GamespyDirect2gameOrders.profile_id == sa.bindparam("actor")),
                (GamespyDirect2gameOrders.game_id == sa.bindparam("game")),
                (
                    GamespyDirect2gameOrders.quote
                    == sa.cast(sa.type_coerce(sa.bindparam("order"), sa.Text), pg.JSONB)
                ),
                sa.or_(
                    (sa.bindparam("root") == sa.literal("")),
                    (GamespyDirect2gameOrders.root_order_id == sa.bindparam("root")),
                ),
                sa.or_(
                    GamespyDirect2gameOrders.purchase_status.is_not(None),
                    (
                        GamespyDirect2gameOrders.quoted_at
                        > (
                            sa.func.now()
                            - sa.cast(sa.literal("30 minutes"), pg.INTERVAL)
                        )
                    ),
                ),
            )
        )
        .order_by(
            sa.case(
                (
                    GamespyDirect2gameOrders.purchase_status.in_(
                        [sa.literal("ok"), sa.literal("pending")]
                    ),
                    sa.literal(2),
                ),
                (GamespyDirect2gameOrders.purchase_status.is_(None), sa.literal(1)),
                else_=sa.literal(0),
            ).desc(),
            GamespyDirect2gameOrders.quoted_at.desc(),
            GamespyDirect2gameOrders.root_order_id.desc(),
        )
        .limit(sa.literal(1))
        .with_for_update(),
        params,
    )


def query_placed(db: Session, query, params):
    return db.execute(query, params)


def query_placed_placed(db: Session, query, params):
    return db.execute(query, params)


def select_direct2game_orders_history(db: Session, params):
    return db.execute(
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
                (GamespyDirect2gameOrders.profile_id == sa.bindparam("actor")),
                (GamespyDirect2gameOrders.game_id == sa.bindparam("game")),
                GamespyDirect2gameOrders.purchased_at.is_not(None),
                sa.select(sa.literal(1))
                .select_from(GamespyDirect2gameStores)
                .where(
                    sa.and_(
                        (GamespyDirect2gameStores.game_id == sa.bindparam("game")),
                        (
                            GamespyDirect2gameStores.access_token
                            == sa.bindparam("token")
                        ),
                    )
                )
                .exists(),
            )
        )
        .order_by(
            GamespyDirect2gameOrders.purchased_at,
            GamespyDirect2gameOrders.root_order_id,
        ),
        params,
    )


def select_direct2game_stores_browse(db: Session, params):
    return db.execute(
        sa.select(
            GamespyDirect2gameStores.availability, GamespyDirect2gameStores.extensions
        )
        .select_from(GamespyDirect2gameStores)
        .where(
            sa.and_(
                (GamespyDirect2gameStores.game_id == sa.bindparam("game")),
                (GamespyDirect2gameStores.version == sa.bindparam("version")),
                (GamespyDirect2gameStores.region == sa.bindparam("region")),
                (GamespyDirect2gameStores.access_token == sa.bindparam("token")),
            )
        ),
        params,
    )


def select_direct2game_items_browse(db: Session, params):
    c_ref = (
        sa.func.unnest(GamespyDirect2gameItems.categories)
        .table_valued("c")
        .render_derived()
    )
    return db.execute(
        sa.select(
            GamespyDirect2gameItems.game_id,
            GamespyDirect2gameItems.version,
            GamespyDirect2gameItems.region,
            GamespyDirect2gameItems.access_token,
            GamespyDirect2gameItems.item_id,
            GamespyDirect2gameItems.external_id,
            GamespyDirect2gameItems.name,
            GamespyDirect2gameItems.price_cents,
            GamespyDirect2gameItems.tax_cents,
            GamespyDirect2gameItems.culture_code,
            GamespyDirect2gameItems.currency_code,
            GamespyDirect2gameItems.release_date,
            GamespyDirect2gameItems.file_size_bytes,
            GamespyDirect2gameItems.publisher,
            GamespyDirect2gameItems.developer,
            GamespyDirect2gameItems.summary,
            GamespyDirect2gameItems.package_id,
            GamespyDirect2gameItems.categories,
            GamespyDirect2gameItems.images,
            GamespyDirect2gameItems.extensions,
        )
        .select_from(GamespyDirect2gameItems)
        .where(
            sa.and_(
                (GamespyDirect2gameItems.game_id == sa.bindparam("game")),
                (GamespyDirect2gameItems.version == sa.bindparam("version")),
                (GamespyDirect2gameItems.region == sa.bindparam("region")),
                (GamespyDirect2gameItems.access_token == sa.bindparam("token")),
                sa.or_(
                    sa.cast(sa.bindparam("item"), sa.BigInteger).is_(None),
                    (GamespyDirect2gameItems.item_id == sa.bindparam("item")),
                ),
                sa.or_(
                    sa.cast(sa.bindparam("category"), sa.Text).is_(None),
                    sa.select(sa.literal(1))
                    .select_from(c_ref)
                    .where(
                        sa.func.lower(c_ref.c.c)
                        == sa.func.lower(sa.bindparam("category"))
                    )
                    .exists(),
                ),
            )
        )
        .order_by(GamespyDirect2gameItems.item_id),
        params,
    )


def select_direct2game_stores_accounts(db: Session, params):
    return db.scalar(
        sa.select(sa.literal(1))
        .select_from(GamespyDirect2gameStores)
        .where(
            sa.and_(
                (GamespyDirect2gameStores.game_id == sa.bindparam("game")),
                (GamespyDirect2gameStores.availability == sa.literal("available")),
            )
        )
        .limit(sa.literal(1)),
        params,
    )


def select_direct2game_accounts_accounts(db: Session, params):
    return db.execute(
        sa.select(
            GamespyDirect2gameAccounts.account_id,
            GamespyDirect2gameAccounts.label,
            GamespyDirect2gameAccounts.expires_at,
            sa.and_(
                GamespyDirect2gameAccounts.valid,
                (GamespyDirect2gameAccounts.expires_at > sa.func.now()),
            ).label("usable"),
            GamespyDirect2gameAccounts.is_default,
        )
        .select_from(GamespyDirect2gameAccounts)
        .where(
            sa.and_(
                (GamespyDirect2gameAccounts.game_id == sa.bindparam("game")),
                (GamespyDirect2gameAccounts.profile_id == sa.bindparam("actor")),
                sa.or_(
                    sa.not_(sa.bindparam("valid")),
                    sa.and_(
                        GamespyDirect2gameAccounts.valid,
                        (GamespyDirect2gameAccounts.expires_at > sa.func.now()),
                    ),
                ),
            )
        )
        .order_by(
            GamespyDirect2gameAccounts.is_default.desc(),
            GamespyDirect2gameAccounts.account_id,
        ),
        params,
    )


def select_direct2game_downloads_download(db: Session, params):
    return db.execute(
        sa.select(GamespyDirect2gameDownloads.url, GamespyDirect2gameDownloads.headers)
        .select_from(
            sa.join(
                GamespyDirect2gameDownloads,
                GamespyDirect2gameOwned,
                sa.and_(
                    GamespyDirect2gameDownloads.game_id
                    == GamespyDirect2gameOwned.game_id,
                    GamespyDirect2gameDownloads.item_id
                    == GamespyDirect2gameOwned.item_id,
                ),
            )
        )
        .where(
            sa.and_(
                (GamespyDirect2gameDownloads.game_id == sa.bindparam("game")),
                (GamespyDirect2gameOwned.profile_id == sa.bindparam("actor")),
                (GamespyDirect2gameDownloads.file_id == sa.bindparam("file")),
            )
        ),
        params,
    )


def select_direct2game_items_activation(db: Session, params):
    return db.execute(
        sa.select(
            GamespyDirect2gameItems.item_id,
            GamespyDirect2gameEntitlements.activation_code,
        )
        .select_from(
            sa.join(
                sa.join(
                    GamespyDirect2gameItems,
                    GamespyDirect2gameOwned,
                    sa.and_(
                        GamespyDirect2gameItems.game_id
                        == GamespyDirect2gameOwned.game_id,
                        GamespyDirect2gameItems.item_id
                        == GamespyDirect2gameOwned.item_id,
                    ),
                ),
                GamespyDirect2gameEntitlements,
                sa.and_(
                    GamespyDirect2gameItems.game_id
                    == GamespyDirect2gameEntitlements.game_id,
                    GamespyDirect2gameItems.item_id
                    == GamespyDirect2gameEntitlements.item_id,
                    GamespyDirect2gameOwned.profile_id
                    == GamespyDirect2gameEntitlements.profile_id,
                ),
            )
        )
        .where(
            sa.and_(
                (GamespyDirect2gameItems.game_id == sa.bindparam("game")),
                (GamespyDirect2gameOwned.profile_id == sa.bindparam("actor")),
                (GamespyDirect2gameItems.package_id == sa.bindparam("package")),
                GamespyDirect2gameEntitlements.enabled,
                GamespyDirect2gameEntitlements.activation_code.is_not(None),
            )
        ),
        params,
    )


def select_direct2game_downloads_updates(db: Session, params):
    return db.execute(
        sa.select(
            GamespyDirect2gameDownloads.game_id,
            GamespyDirect2gameDownloads.item_id,
            GamespyDirect2gameDownloads.download_url_id,
            GamespyDirect2gameDownloads.file_id,
            GamespyDirect2gameDownloads.sequence,
            GamespyDirect2gameDownloads.name,
            GamespyDirect2gameDownloads.asset_type,
            GamespyDirect2gameDownloads.version,
            GamespyDirect2gameDownloads.url,
            GamespyDirect2gameDownloads.headers,
            GamespyDirect2gameDownloads.requirement,
        )
        .select_from(
            sa.join(
                GamespyDirect2gameDownloads,
                GamespyDirect2gameOwned,
                sa.and_(
                    GamespyDirect2gameDownloads.game_id
                    == GamespyDirect2gameOwned.game_id,
                    GamespyDirect2gameDownloads.item_id
                    == GamespyDirect2gameOwned.item_id,
                ),
            )
        )
        .where(
            sa.and_(
                (GamespyDirect2gameDownloads.game_id == sa.bindparam("game")),
                (GamespyDirect2gameOwned.profile_id == sa.bindparam("actor")),
            )
        )
        .order_by(
            GamespyDirect2gameDownloads.item_id,
            GamespyDirect2gameDownloads.download_url_id,
        ),
        params,
    )
