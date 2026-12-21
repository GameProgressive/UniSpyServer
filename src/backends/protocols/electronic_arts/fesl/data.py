import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session, aliased

from backends.library.database.partner_auth import PartnerToken
from backends.library.database.protocols.electronic_arts import (
    EaFeslAccounts,
    EaFeslEntitlements,
    EaFeslGameFeatures,
    EaFeslGrants,
    EaFeslPersonas,
    EaFeslSessions,
    EaFeslTitleData,
)


def select_fesl_title_data(db: Session, params):
    return db.execute(
        sa.select(
            EaFeslTitleData.domain,
            EaFeslTitleData.min_ping_sites_to_ping,
            EaFeslTitleData.ping_sites,
            EaFeslTitleData.telemetry_token,
            EaFeslTitleData.telemetry_enabled,
            EaFeslTitleData.telemetry_disabled,
            EaFeslTitleData.telemetry_filters,
        )
        .select_from(EaFeslTitleData)
        .where(EaFeslTitleData.domain == sa.bindparam("domain")),
        params,
    )


def insert_fesl_sessions(db: Session, params):
    incoming = pg.insert(EaFeslSessions).values(
        {
            "connection_id": sa.bindparam("cid"),
            "expires_at": (
                sa.func.now()
                + (
                    sa.bindparam("timeout")
                    * sa.cast(sa.literal("1 second"), pg.INTERVAL)
                )
            ),
        }
    )
    return db.scalar(
        incoming.on_conflict_do_update(
            index_elements=["connection_id"],
            set_={"expires_at": incoming.excluded.expires_at},
            where=(EaFeslSessions.expires_at > sa.func.now()),
        )
        .returning(EaFeslSessions.sequence)
        .execution_options(dml_strategy="orm"),
        params,
    )


def update_fesl_sessions(db: Session, params):
    return db.execute(
        sa.update(EaFeslSessions)
        .values({"sequence": params["seq"]})
        .where(EaFeslSessions.connection_id == params["cid"])
        .execution_options(synchronize_session=False)
    )


def delete_fesl_sessions(db: Session, params):
    return db.execute(
        sa.delete(EaFeslSessions)
        .where(EaFeslSessions.connection_id == sa.bindparam("cid"))
        .execution_options(synchronize_session=False),
        params,
    )


def select_fesl_sessions(db: Session, params):
    return db.scalar(
        sa.select(sa.literal(1))
        .select_from(EaFeslSessions)
        .where(
            sa.and_(
                (EaFeslSessions.connection_id == sa.bindparam("cid")),
                (EaFeslSessions.expires_at > sa.func.now()),
            )
        ),
        params,
    )


def delete_fesl_sessions_dispatch(db: Session):
    fesl_sessions_alias = aliased(EaFeslSessions, name="fesl_sessions")
    return db.execute(
        sa.delete(EaFeslSessions)
        .where(
            EaFeslSessions.connection_id.in_(
                sa.select(fesl_sessions_alias.connection_id)
                .select_from(fesl_sessions_alias)
                .where(fesl_sessions_alias.expires_at <= sa.func.now())
                .limit(sa.literal(256))
                .with_for_update(skip_locked=True)
            )
        )
        .execution_options(synchronize_session=False)
    )


def delete_fesl_sessions_2(db: Session, params):
    return db.execute(
        sa.delete(EaFeslSessions)
        .where(EaFeslSessions.connection_id == sa.bindparam("cid"))
        .execution_options(synchronize_session=False),
        params,
    )


def update_fesl_sessions_login(db: Session, params):
    return db.execute(
        sa.update(EaFeslSessions)
        .values(
            {
                "user_id": params["uid"],
                "profile_id": params["pid"],
                "lkey": params["lkey"],
            }
        )
        .where(EaFeslSessions.connection_id == params["cid"])
        .execution_options(synchronize_session=False)
    )


def select_fesl_personas(db: Session, params):
    return db.execute(
        sa.select(
            EaFeslAccounts.user_id,
            EaFeslAccounts.account_profile_id,
            EaFeslAccounts.login,
            EaFeslAccounts.email,
            EaFeslAccounts.account_grant,
            EaFeslAccounts.grant_envelope,
            EaFeslAccounts.display_name,
            EaFeslAccounts.country,
            EaFeslAccounts.country_description,
            EaFeslAccounts.parental_email,
            EaFeslAccounts.third_party_mail_flag,
            EaFeslAccounts.dob_day,
            EaFeslAccounts.dob_month,
            EaFeslAccounts.dob_year,
            EaFeslAccounts.zip_code,
            EaFeslAccounts.gender,
            EaFeslAccounts.ea_mail_flag,
            EaFeslAccounts.enabled,
            sa.select(EaFeslPersonas.profile_id)
            .select_from(EaFeslPersonas)
            .where(EaFeslPersonas.user_id == EaFeslAccounts.user_id)
            .order_by(EaFeslPersonas.profile_id)
            .limit(sa.literal(1))
            .scalar_subquery()
            .label("profile_id"),
        )
        .select_from(EaFeslAccounts)
        .where(
            sa.and_(
                EaFeslAccounts.enabled,
                sa.or_(
                    (
                        sa.func.lower(EaFeslAccounts.login)
                        == sa.func.lower(sa.bindparam("login"))
                    ),
                    (
                        sa.func.lower(EaFeslAccounts.email)
                        == sa.func.lower(sa.bindparam("login"))
                    ),
                ),
            )
        )
        .limit(sa.literal(2)),
        params,
    )


def select_fesl_game_features(db: Session, params):
    return db.execute(
        sa.select(
            EaFeslGameFeatures.user_id,
            EaFeslGameFeatures.game_feature_id,
            EaFeslGameFeatures.status,
            EaFeslGameFeatures.entitlement_expiration_days,
            EaFeslGameFeatures.entitlement_expiration_date,
            EaFeslGameFeatures.message,
        )
        .select_from(EaFeslGameFeatures)
        .where(EaFeslGameFeatures.user_id == sa.bindparam("uid"))
        .order_by(EaFeslGameFeatures.game_feature_id),
        params,
    )


def select_preauth(db: Session):
    return db.execute(
        sa.select(sa.func.pg_advisory_xact_lock(sa.literal(646513982104)))
    )


def delete_partner_tokens(db: Session, params):
    return db.execute(
        sa.delete(PartnerToken)
        .where(
            sa.and_(
                PartnerToken.token_hash.in_(
                    sa.select(EaFeslGrants.token_hash)
                    .select_from(EaFeslGrants)
                    .where(EaFeslGrants.expires_at <= sa.bindparam("now"))
                    .order_by(EaFeslGrants.expires_at)
                    .limit(sa.literal(128))
                ),
                (PartnerToken.expires_at <= sa.bindparam("now")),
            )
        )
        .execution_options(synchronize_session=False),
        params,
    )


def insert_fesl_grants(db: Session, params):
    return db.execute(
        pg.insert(EaFeslGrants)
        .from_select(
            ["token_hash", "user_id", "profile_id", "expires_at"],
            sa.select(
                PartnerToken.token_hash,
                sa.bindparam("uid"),
                sa.bindparam("pid"),
                PartnerToken.expires_at,
            )
            .select_from(PartnerToken)
            .where(PartnerToken.token_hash == sa.bindparam("digest")),
            include_defaults=False,
        )
        .execution_options(dml_strategy="orm"),
        params,
    )


def select_fesl_grants(db: Session, params):
    return db.execute(
        sa.select(
            sa.func.count(),
            sa.func.count().filter(
                sa.and_(
                    (EaFeslGrants.user_id == sa.bindparam("uid")),
                    (EaFeslGrants.profile_id == sa.bindparam("pid")),
                )
            ),
        )
        .select_from(
            sa.join(
                EaFeslGrants,
                PartnerToken,
                EaFeslGrants.token_hash == PartnerToken.token_hash,
            )
        )
        .where(
            sa.and_(
                (PartnerToken.expires_at > sa.bindparam("now")),
                sa.not_(PartnerToken.revoked),
            )
        ),
        params,
    )


def select_fesl_entitlements(db: Session, params):
    return db.execute(
        sa.select(
            EaFeslEntitlements.user_id,
            EaFeslEntitlements.entitlement_id,
            EaFeslEntitlements.entitlement_tag,
            EaFeslEntitlements.status,
            EaFeslEntitlements.group_name,
            EaFeslEntitlements.product_catalog,
            EaFeslEntitlements.product_id,
            EaFeslEntitlements.expires,
            EaFeslEntitlements.grant_start_date,
            EaFeslEntitlements.grant_end_date,
            EaFeslEntitlements.attributes,
        )
        .select_from(EaFeslEntitlements)
        .where(EaFeslEntitlements.user_id == sa.bindparam("uid"))
        .order_by(EaFeslEntitlements.entitlement_id),
        params,
    )


def select_fesl_personas_reply(db: Session, params):
    return db.scalar(
        sa.select(EaFeslPersonas.profile_id)
        .select_from(EaFeslPersonas)
        .where(
            sa.and_(
                (EaFeslPersonas.user_id == sa.bindparam("uid")),
                (
                    sa.func.lower(EaFeslPersonas.name)
                    == sa.func.lower(sa.bindparam("name"))
                ),
            )
        ),
        params,
    )


def update_fesl_sessions_reply(db: Session, params):
    return db.execute(
        sa.update(EaFeslSessions)
        .values({"profile_id": params["pid"]})
        .where(EaFeslSessions.connection_id == params["cid"])
        .execution_options(synchronize_session=False)
    )


def select_fesl_personas_2(db: Session, params):
    return db.scalars(
        sa.select(EaFeslPersonas.name)
        .select_from(EaFeslPersonas)
        .where(EaFeslPersonas.user_id == sa.bindparam("uid"))
        .order_by(EaFeslPersonas.profile_id),
        params,
    )


def select_fesl_sessions_reply(db: Session, params):
    return db.execute(
        sa.select(
            EaFeslAccounts.user_id,
            EaFeslAccounts.account_profile_id,
            EaFeslAccounts.login,
            EaFeslAccounts.email,
            EaFeslAccounts.account_grant,
            EaFeslAccounts.grant_envelope,
            EaFeslAccounts.display_name,
            EaFeslAccounts.country,
            EaFeslAccounts.country_description,
            EaFeslAccounts.parental_email,
            EaFeslAccounts.third_party_mail_flag,
            EaFeslAccounts.dob_day,
            EaFeslAccounts.dob_month,
            EaFeslAccounts.dob_year,
            EaFeslAccounts.zip_code,
            EaFeslAccounts.gender,
            EaFeslAccounts.ea_mail_flag,
            EaFeslAccounts.enabled,
            EaFeslSessions.profile_id,
            EaFeslSessions.lkey,
            EaFeslPersonas.name.label("persona"),
        )
        .select_from(
            sa.join(
                sa.join(
                    EaFeslSessions,
                    EaFeslAccounts,
                    EaFeslSessions.user_id == EaFeslAccounts.user_id,
                ),
                EaFeslPersonas,
                sa.and_(
                    EaFeslSessions.user_id == EaFeslPersonas.user_id,
                    EaFeslSessions.profile_id == EaFeslPersonas.profile_id,
                ),
                isouter=True,
            )
        )
        .where(
            sa.and_(
                (EaFeslSessions.connection_id == sa.bindparam("cid")),
                EaFeslAccounts.enabled,
            )
        ),
        params,
    )


def create_linked_account(
    name: str, email: str, verifier: str, session: Session
) -> bool:
    """Create a first-login account and persona, never replace an existing identity."""
    import secrets

    from sqlalchemy.exc import IntegrityError

    uid, profile = (1 + secrets.randbelow(2**31 - 1) for _ in range(2))
    try:
        with session.begin_nested():
            session.execute(
                pg.insert(EaFeslAccounts).values(
                    user_id=uid,
                    account_profile_id=profile,
                    login=name,
                    email=email,
                    account_grant=verifier,
                    display_name=name,
                )
            )
            session.execute(
                pg.insert(EaFeslPersonas).values(
                    user_id=uid, profile_id=profile, name=name
                )
            )
        return True
    except IntegrityError:
        return False
