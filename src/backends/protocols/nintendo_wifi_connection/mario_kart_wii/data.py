import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session, aliased

from backends.library.database.protocols.nintendo_wifi_connection import (
    DwcMkwActive,
    DwcMkwCompetitions,
    DwcMkwContests,
    DwcMkwDownloads,
    DwcMkwLocalizations,
    DwcMkwRegions,
)


def select_mkw_active(db: Session, params):
    ghosts_alias = aliased(DwcMkwDownloads, name="ghosts")
    return db.execute(
        sa.select(
            DwcMkwActive.course_id,
            DwcMkwActive.event_id,
            DwcMkwActive.active_from,
            DwcMkwActive.active_until,
            DwcMkwLocalizations.details,
            DwcMkwCompetitions.rkc_payload,
            DwcMkwDownloads.payload.label("tracks"),
            ghosts_alias.payload.label("ghosts"),
        )
        .select_from(
            sa.join(
                sa.join(
                    sa.join(
                        sa.join(
                            DwcMkwActive,
                            DwcMkwLocalizations,
                            sa.and_(
                                DwcMkwActive.game_id == DwcMkwLocalizations.game_id,
                                DwcMkwActive.competition_id
                                == DwcMkwLocalizations.competition_id,
                                DwcMkwActive.region == DwcMkwLocalizations.region,
                                DwcMkwActive.language == DwcMkwLocalizations.language,
                            ),
                        ),
                        DwcMkwCompetitions,
                        sa.and_(
                            DwcMkwActive.game_id == DwcMkwCompetitions.game_id,
                            DwcMkwActive.competition_id
                            == DwcMkwCompetitions.competition_id,
                        ),
                    ),
                    DwcMkwDownloads,
                    sa.and_(
                        (DwcMkwDownloads.game_id == DwcMkwActive.game_id),
                        (DwcMkwDownloads.file_name == sa.bindparam("tracks")),
                    ),
                    isouter=True,
                ),
                ghosts_alias,
                sa.and_(
                    (ghosts_alias.game_id == DwcMkwActive.game_id),
                    (ghosts_alias.file_name == sa.bindparam("ghosts")),
                ),
                isouter=True,
            )
        )
        .where(
            sa.and_(
                (DwcMkwActive.game_id == sa.bindparam("game")),
                (DwcMkwActive.region == sa.bindparam("region")),
                (DwcMkwActive.language == sa.bindparam("language")),
            )
        ),
        params,
    )


def select_mkw_downloads(db: Session, params):
    return db.execute(
        sa.select(
            DwcMkwDownloads.payload,
            DwcMkwDownloads.content_type,
            DwcMkwDownloads.updated_at,
        )
        .select_from(DwcMkwDownloads)
        .where(
            sa.and_(
                (DwcMkwDownloads.game_id == sa.bindparam("game")),
                (DwcMkwDownloads.file_name == sa.bindparam("name")),
            )
        ),
        params,
    )


def delete_mkw_downloads(db: Session, params):
    return db.execute(
        sa.delete(DwcMkwDownloads)
        .where(
            sa.and_(
                (DwcMkwDownloads.game_id == sa.bindparam("game")),
                (DwcMkwDownloads.file_name == sa.bindparam("name")),
            )
        )
        .execution_options(synchronize_session=False),
        params,
    )


def insert_mkw_downloads(db: Session, params):
    incoming = pg.insert(DwcMkwDownloads).values(
        {
            "game_id": sa.bindparam("game"),
            "file_name": sa.bindparam("name"),
            "payload": sa.bindparam("payload"),
            "content_type": sa.bindparam("type"),
        }
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["game_id", "file_name"],
            set_={
                "payload": incoming.excluded.payload,
                "content_type": incoming.excluded.content_type,
                "updated_at": sa.func.now(),
            },
        ).execution_options(dml_strategy="orm"),
        params,
    )


def select_activate(db: Session, params):
    return db.execute(
        sa.select(
            sa.func.pg_advisory_xact_lock(
                sa.func.hashtextextended(sa.bindparam("locale"), sa.literal(0))
            )
        ),
        params,
    )


def insert_mkw_active(db: Session, params):
    incoming = pg.insert(DwcMkwActive).values(
        {
            "game_id": sa.bindparam("game"),
            "competition_id": sa.bindparam("id"),
            "region": sa.bindparam("region"),
            "language": sa.bindparam("language"),
            "course_id": sa.bindparam("course"),
            "event_id": sa.bindparam("event"),
            "active_from": sa.bindparam("start"),
            "active_until": sa.bindparam("end"),
        }
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["game_id", "region", "language"],
            set_={
                "competition_id": incoming.excluded.competition_id,
                "course_id": incoming.excluded.course_id,
                "event_id": incoming.excluded.event_id,
                "active_from": incoming.excluded.active_from,
                "active_until": incoming.excluded.active_until,
            },
        ).execution_options(dml_strategy="orm"),
        params,
    )


def select_mkw_localizations(db: Session, params):
    return db.scalar(
        sa.select(DwcMkwLocalizations.competition_id)
        .select_from(DwcMkwLocalizations)
        .where(
            sa.and_(
                (DwcMkwLocalizations.game_id == sa.bindparam("game")),
                (DwcMkwLocalizations.region == sa.bindparam("region")),
                (DwcMkwLocalizations.language == sa.bindparam("language")),
            )
        )
        .order_by(
            (DwcMkwLocalizations.competition_id <= sa.bindparam("anchor")),
            DwcMkwLocalizations.competition_id,
        )
        .limit(sa.literal(1)),
        params,
    )


def select_mkw_localizations_activate(db: Session, params):
    return db.execute(
        sa.select(
            DwcMkwLocalizations.details,
            DwcMkwCompetitions.rkc_payload,
            DwcMkwCompetitions.rkc_source,
            DwcMkwCompetitions.max_time_ms,
        )
        .select_from(
            sa.join(
                DwcMkwLocalizations,
                DwcMkwCompetitions,
                sa.and_(
                    DwcMkwLocalizations.game_id == DwcMkwCompetitions.game_id,
                    DwcMkwLocalizations.competition_id
                    == DwcMkwCompetitions.competition_id,
                ),
            )
        )
        .where(
            sa.and_(
                (DwcMkwLocalizations.game_id == sa.bindparam("game")),
                (DwcMkwLocalizations.competition_id == sa.bindparam("id")),
                (DwcMkwLocalizations.region == sa.bindparam("region")),
                (DwcMkwLocalizations.language == sa.bindparam("language")),
            )
        )
        .with_for_update(read=True, of=[DwcMkwLocalizations, DwcMkwCompetitions]),
        params,
    )


def select_mkw_active_activate(db: Session, params):
    return db.scalar(
        sa.select(DwcMkwActive.competition_id)
        .select_from(DwcMkwActive)
        .where(
            sa.and_(
                (DwcMkwActive.game_id == sa.bindparam("game")),
                (DwcMkwActive.region == sa.bindparam("region")),
                (DwcMkwActive.language == sa.bindparam("language")),
            )
        ),
        params,
    )


def insert_mkw_regions(db: Session, params):
    incoming = pg.insert(DwcMkwRegions).values(
        {
            "game_id": sa.bindparam("game"),
            "region_id": sa.bindparam("region"),
            "region_name": sa.bindparam("name"),
        }
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["game_id", "region_id"],
            set_={"region_name": incoming.excluded.region_name},
        ).execution_options(dml_strategy="orm"),
        params,
    )


def insert_mkw_contests(db: Session, params):
    incoming = pg.insert(DwcMkwContests).values(
        {
            "game_id": sa.bindparam("game"),
            "region_id": sa.bindparam("region"),
            "course_id": sa.bindparam("course"),
            "contest_message": sa.bindparam("contest"),
            "special_message": sa.bindparam("special"),
            "ghosts": sa.cast(
                sa.type_coerce(sa.bindparam("ghosts"), sa.Text), pg.JSONB
            ),
        }
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["game_id", "region_id", "course_id"],
            set_={
                "contest_message": incoming.excluded.contest_message,
                "special_message": incoming.excluded.special_message,
                "ghosts": incoming.excluded.ghosts,
            },
        ).execution_options(dml_strategy="orm"),
        params,
    )


def insert_mkw_competitions(db: Session, params):
    incoming = pg.insert(DwcMkwCompetitions).values(
        {
            "game_id": sa.bindparam("game"),
            "competition_id": sa.bindparam("id"),
            "rkc_payload": sa.bindparam("payload"),
            "rkc_source": sa.bindparam("source"),
            "max_time_ms": sa.bindparam("limit"),
        }
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["game_id", "competition_id"],
            set_={
                "rkc_payload": incoming.excluded.rkc_payload,
                "rkc_source": incoming.excluded.rkc_source,
                "max_time_ms": incoming.excluded.max_time_ms,
            },
        ).execution_options(dml_strategy="orm"),
        params,
    )


def insert_mkw_localizations(db: Session, params):
    incoming = pg.insert(DwcMkwLocalizations).from_select(
        ["game_id", "competition_id", "region", "language", "details"],
        sa.select(
            DwcMkwCompetitions.game_id,
            DwcMkwCompetitions.competition_id,
            sa.bindparam("region"),
            sa.bindparam("language"),
            sa.cast(sa.type_coerce(sa.bindparam("details"), sa.Text), pg.JSONB),
        )
        .select_from(DwcMkwCompetitions)
        .where(
            sa.and_(
                (DwcMkwCompetitions.game_id == sa.bindparam("game")),
                (DwcMkwCompetitions.competition_id == sa.bindparam("id")),
            )
        ),
        include_defaults=False,
    )
    return db.scalar(
        incoming.on_conflict_do_update(
            index_elements=["game_id", "competition_id", "region", "language"],
            set_={"details": incoming.excluded.details},
        )
        .returning(DwcMkwLocalizations.competition_id)
        .execution_options(dml_strategy="orm"),
        params,
    )
