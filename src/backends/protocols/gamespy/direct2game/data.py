from sqlalchemy import text
from sqlalchemy.orm import Session


def select_direct2game_orders(db: Session, params):
    return db.execute(
        text("""
        SELECT g.game_id,g.game_name FROM gamespy.direct2game_orders o
        JOIN gamespy.games g USING(game_id) WHERE o.root_order_id=:root
            AND o.profile_id=:actor AND o.purchased_at IS NOT NULL AND NOT g.disabled
    """),
        params,
    )


def select_direct2game_stores(db: Session, params):
    return db.scalar(
        text("""
            SELECT 1 FROM gamespy.direct2game_stores
            WHERE game_id=:game AND status_id=10 LIMIT 1 FOR SHARE
        """),
        params,
    )


def select_direct2game_accounts(db: Session, params):
    return db.execute(
        text("""
        SELECT valid AND expires_at>now() AS active,status_code
        FROM gamespy.direct2game_accounts
        WHERE profile_id=:actor AND game_id=:game AND account_id=:account FOR SHARE
    """),
        params,
    )


def select_direct2game_items(db: Session, params):
    return db.execute(
        text("""
        SELECT i.*,s.status_id FROM gamespy.direct2game_items i
        JOIN gamespy.direct2game_stores s USING(game_id,version,region,access_token)
        WHERE i.game_id=:game AND i.item_id=ANY(:ids)
        ORDER BY i.item_id FOR SHARE
    """),
        params,
    )


def insert_direct2game_orders(db: Session, params):
    return db.execute(
        text("""
        INSERT INTO gamespy.direct2game_orders(root_order_id,profile_id,game_id,quote,quote_status,line_status)
        VALUES(:root,:actor,:game,CAST(:quote AS jsonb),:status,:lines) RETURNING quoted_at
    """),
        params,
    )


def select_direct2game_downloads(db: Session, params):
    return db.execute(
        text("""
            SELECT item_id,download_url_id,file_id,sequence,asset_type,version,name
            FROM gamespy.direct2game_downloads WHERE game_id=:game AND item_id=ANY(:ids)
            ORDER BY item_id,sequence,download_url_id FOR SHARE
        """),
        params,
    )


def select_direct2game_entitlements(db: Session, params):
    return db.execute(
        text("""
            SELECT * FROM gamespy.direct2game_entitlements
            WHERE profile_id=:actor AND game_id=:game AND item_id=ANY(:ids)
            ORDER BY item_id FOR SHARE
        """),
        params,
    )


def update_direct2game_orders(db: Session, params):
    return db.execute(
        text("""
        UPDATE gamespy.direct2game_orders
        SET purchased_at=coalesce(purchased_at,now()),purchase=CAST(:receipt AS jsonb),
            purchase_status=:status,owned_ids=:owned WHERE root_order_id=:root
    """),
        params,
    )


def select_direct2game_orders_place(db: Session, params):
    return db.execute(
        text("""
        SELECT * FROM gamespy.direct2game_orders
        WHERE profile_id=:actor AND game_id=:game AND quote=CAST(:order AS jsonb)
          AND (:root='' OR root_order_id=:root)
          AND (purchase_status IS NOT NULL OR quoted_at>now()-interval '30 minutes')
        ORDER BY CASE WHEN purchase_status IN (1,61) THEN 2
                      WHEN purchase_status IS NULL THEN 1 ELSE 0 END DESC,
                 quoted_at DESC,root_order_id DESC LIMIT 1 FOR UPDATE
    """),
        params,
    )


def query_placed(db: Session, query, params):
    return db.execute(query, params)


def query_placed_placed(db: Session, query, params):
    return db.execute(query, params)


def select_direct2game_orders_history(db: Session, params):
    return db.execute(
        text("""
        SELECT * FROM gamespy.direct2game_orders
        WHERE profile_id=:actor AND game_id=:game AND purchased_at IS NOT NULL
          AND EXISTS(SELECT FROM gamespy.direct2game_stores WHERE game_id=:game AND access_token=:token)
        ORDER BY purchased_at,root_order_id
    """),
        params,
    )


def select_direct2game_stores_browse(db: Session, params):
    return db.execute(
        text("""
        SELECT status_id,extensions FROM gamespy.direct2game_stores
        WHERE game_id=:game AND version=:version AND region=:region AND access_token=:token
    """),
        params,
    )


def select_direct2game_items_browse(db: Session, params):
    return db.execute(
        text("""
        SELECT * FROM gamespy.direct2game_items
        WHERE game_id=:game AND version=:version AND region=:region AND access_token=:token
            AND (CAST(:item AS bigint) IS NULL OR item_id=:item)
            AND (CAST(:category AS text) IS NULL OR EXISTS(
                SELECT FROM unnest(categories) c WHERE lower(c)=lower(:category)))
        ORDER BY item_id
    """),
        params,
    )


def select_direct2game_stores_accounts(db: Session, params):
    return db.scalar(
        text(
            "SELECT 1 FROM gamespy.direct2game_stores WHERE game_id=:game AND status_id=10 LIMIT 1"
        ),
        params,
    )


def select_direct2game_accounts_accounts(db: Session, params):
    return db.execute(
        text("""
        SELECT account_id,label,expires_at,(valid AND expires_at>now()) AS usable,is_default
        FROM gamespy.direct2game_accounts WHERE game_id=:game AND profile_id=:actor
          AND (NOT :valid OR (valid AND expires_at>now()))
        ORDER BY is_default DESC,account_id
    """),
        params,
    )


def select_direct2game_downloads_download(db: Session, params):
    return db.execute(
        text("""
        SELECT d.url,d.headers FROM gamespy.direct2game_downloads d
        JOIN gamespy.direct2game_owned o USING(game_id,item_id)
        WHERE d.game_id=:game AND o.profile_id=:actor AND d.file_id=:file
    """),
        params,
    )


def select_direct2game_items_activation(db: Session, params):
    return db.execute(
        text("""
        SELECT i.item_id,e.activation_code FROM gamespy.direct2game_items i
        JOIN gamespy.direct2game_owned o USING(game_id,item_id)
        JOIN gamespy.direct2game_entitlements e USING(game_id,item_id,profile_id)
        WHERE i.game_id=:game AND o.profile_id=:actor AND i.package_id=:package
            AND e.enabled AND e.activation_code IS NOT NULL
    """),
        params,
    )


def select_direct2game_downloads_updates(db: Session, params):
    return db.execute(
        text("""
        SELECT d.* FROM gamespy.direct2game_downloads d
        JOIN gamespy.direct2game_owned o USING(game_id,item_id)
        WHERE d.game_id=:game AND o.profile_id=:actor ORDER BY d.item_id,d.download_url_id
    """),
        params,
    )
