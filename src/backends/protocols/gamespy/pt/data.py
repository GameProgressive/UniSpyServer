from sqlalchemy import text
from sqlalchemy.orm import Session


def select_pt_subscriptions(db: Session, params):
    return db.scalar(
        text("""
        SELECT 1 FROM gamespy.pt_subscriptions s JOIN gamespy.users u ON u.id=s.user_id
        WHERE u.id=:uid AND lower(u.email)=lower(:email) AND NOT u.deleted AND NOT u.banned
          AND s.tier>0 AND (s.expires_at IS NULL OR s.expires_at>now())
    """),
        params,
    )


def with_pt_files(db: Session, params):
    return db.execute(
        text("""
        WITH selected AS (
          SELECT * FROM gamespy.pt_files WHERE file_id=:id AND gamename IN ('',:game)
          ORDER BY (gamename=:game) DESC LIMIT 1
        )
        SELECT description,size,name,url FROM selected LEFT JOIN gamespy.pt_file_mirrors
          USING (file_id,gamename) ORDER BY display_order LIMIT :limit
    """),
        params,
    )


def insert_pt_products(db: Session, params):
    return db.execute(
        text("""
        INSERT INTO gamespy.pt_products AS t (product_id,gamename,first_seen,last_seen)
        VALUES (:product,coalesce(:game,''),:ts,:ts) ON CONFLICT (product_id)
        DO UPDATE SET last_seen=greatest(t.last_seen,excluded.last_seen),
        gamename=coalesce(nullif(t.gamename,''),excluded.gamename)
    """),
        params,
    )


def insert_pt_distributions(db: Session, params):
    return db.execute(
        text("""
        INSERT INTO gamespy.pt_distributions AS t (product_id,distribution_id,first_seen,last_seen)
        VALUES (:product,:dist,:ts,:ts) ON CONFLICT (product_id,distribution_id)
        DO UPDATE SET last_seen=greatest(t.last_seen,excluded.last_seen)
    """),
        params,
    )


def insert_pt_versions(db: Session, params):
    return db.execute(
        text("""
        INSERT INTO gamespy.pt_versions AS t (product_id,version_unique_id,display_name,first_seen,last_seen)
        VALUES (:product,:version,:version,:ts,:ts) ON CONFLICT (product_id,version_unique_id)
        DO UPDATE SET last_seen=greatest(t.last_seen,excluded.last_seen)
    """),
        params,
    )


def insert_pt_usage_events(db: Session, params):
    return db.execute(
        text("""
        INSERT INTO gamespy.pt_usage_events
        (user_id,product_id,version_unique_id,distribution_id,unique_id,gamename,created_at,event_kind)
        VALUES (:uid,:product,:version,:dist,:unique,:game,:ts,:kind)
    """),
        params,
    )


def insert_pt_usage_hourly(db: Session, params):
    return db.execute(
        text("""
        INSERT INTO gamespy.pt_usage_hourly AS t
        (bucket_start,product_id,version_unique_id,distribution_id,installs,upgrades,uses)
        VALUES (:bucket,:product,:version,:dist,:installs,:upgrades,1)
        ON CONFLICT (bucket_start,product_id,version_unique_id,distribution_id)
        DO UPDATE SET installs=t.installs+excluded.installs,upgrades=t.upgrades+excluded.upgrades,uses=t.uses+1
    """),
        params,
    )


def select_pt_usage_state(db: Session, params):
    return db.scalar(
        text("""
            SELECT current_version FROM gamespy.pt_usage_state
            WHERE product_id=:product AND user_identity=:identity FOR UPDATE
        """),
        params,
    )


def insert_pt_usage_state(db: Session, params):
    return db.execute(
        text("""
            INSERT INTO gamespy.pt_usage_state AS t
            (product_id,user_identity,current_version,current_distribution_id,first_seen,last_seen)
            VALUES (:product,:identity,:version,:dist,:ts,:ts)
            ON CONFLICT (product_id,user_identity) DO UPDATE SET
              current_version=excluded.current_version,current_distribution_id=excluded.current_distribution_id,
              last_seen=greatest(t.last_seen,excluded.last_seen)
        """),
        params,
    )


def with_pt_current_versions(db: Session, params):
    return db.execute(
        text("""
        WITH target AS (
            SELECT product_id,version_unique_id FROM gamespy.pt_current_versions
            WHERE product_id=:product AND (any_distribution OR distribution_id=:dist)
            ORDER BY any_distribution LIMIT 1
        )
        SELECT r.mandatory,r.file_id,r.download_url,coalesce(nullif(v.display_name,''),r.end_version) AS title
        FROM target t JOIN gamespy.pt_products p USING(product_id)
        JOIN gamespy.pt_versions s ON s.product_id=t.product_id AND s.version_unique_id=:version
        LEFT JOIN gamespy.pt_versions v ON v.product_id=t.product_id AND v.version_unique_id=t.version_unique_id
        JOIN gamespy.pt_patch_routes r ON r.product_id=t.product_id AND r.end_version=t.version_unique_id
        WHERE p.enabled AND NOT s.internal AND r.enabled AND r.end_version<>:version
          AND (r.any_start_version OR r.start_version=:version) AND (r.any_distribution OR r.distribution_id=:dist)
        ORDER BY r.any_start_version,r.any_distribution,r.route_id LIMIT 1
    """),
        params,
    )
