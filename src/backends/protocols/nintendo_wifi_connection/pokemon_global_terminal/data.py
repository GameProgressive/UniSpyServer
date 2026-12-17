import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.protocols.nintendo_wifi_connection import (
    DwcPkmnTerminalGallery,
    DwcPkmnTerminalVideos,
    DwcPkmnTrainerPeriods,
    DwcPkmnTrainerScores,
)


def insert_pkmn_terminal_gallery(db: Session, params):
    return db.scalar(
        pg.insert(DwcPkmnTerminalGallery)
        .values(
            {
                "kind": sa.bindparam("kind"),
                "pid": sa.bindparam("pid"),
                "category": sa.bindparam("category"),
                "data": sa.bindparam("data"),
            }
        )
        .returning(DwcPkmnTerminalGallery.serial)
        .execution_options(dml_strategy="orm"),
        params,
    )


def select_pkmn_terminal_gallery(db: Session, params):
    return db.execute(
        sa.select(
            DwcPkmnTerminalGallery.serial,
            DwcPkmnTerminalGallery.pid,
            DwcPkmnTerminalGallery.data,
        )
        .select_from(DwcPkmnTerminalGallery)
        .where(
            sa.and_(
                (DwcPkmnTerminalGallery.kind == sa.bindparam("kind")),
                (DwcPkmnTerminalGallery.category == sa.bindparam("category")),
            )
        )
        .order_by(DwcPkmnTerminalGallery.serial.desc())
        .limit(sa.bindparam("limit")),
        params,
    )


def insert_pkmn_terminal_videos(db: Session, params):
    return db.execute(
        pg.insert(DwcPkmnTerminalVideos)
        .values(
            {
                "id": sa.bindparam("key"),
                "serial": sa.bindparam("serial"),
                "gen": sa.bindparam("gen"),
                "pid": sa.bindparam("pid"),
                "header": sa.bindparam("header"),
                "data": sa.bindparam("data"),
                "signature": sa.bindparam("signature"),
                "metagame": sa.bindparam("metagame"),
                "country": sa.bindparam("country"),
                "region": sa.bindparam("region"),
                "party": sa.bindparam("party"),
            }
        )
        .execution_options(dml_strategy="orm"),
        params,
    )


def select_upload_video(db: Session):
    return db.execute(sa.select(sa.func.nextval(sa.literal("dwc.pkmn_video_id"))))


def select_pkmn_terminal_videos(db: Session, params):
    return db.execute(
        sa.select(
            DwcPkmnTerminalVideos.serial,
            DwcPkmnTerminalVideos.pid,
            DwcPkmnTerminalVideos.header,
        )
        .select_from(DwcPkmnTerminalVideos)
        .where(
            sa.and_(
                (DwcPkmnTerminalVideos.gen == sa.bindparam("gen")),
                (DwcPkmnTerminalVideos.metagame == sa.any_(sa.bindparam("formats"))),
                sa.or_(
                    sa.bindparam("ranked"),
                    sa.and_(
                        sa.or_(
                            (sa.bindparam("species") == sa.literal(65535)),
                            (
                                sa.bindparam("species")
                                == sa.any_(DwcPkmnTerminalVideos.party)
                            ),
                        ),
                        sa.or_(
                            (sa.bindparam("country") == sa.literal(255)),
                            (DwcPkmnTerminalVideos.country == sa.bindparam("country")),
                        ),
                        sa.or_(
                            (sa.bindparam("region") == sa.literal(255)),
                            (DwcPkmnTerminalVideos.region == sa.bindparam("region")),
                        ),
                    ),
                ),
            )
        )
        .order_by(
            sa.case(
                (
                    sa.bindparam("popular"),
                    (
                        DwcPkmnTerminalVideos.popularity
                        * sa.func.power(
                            sa.cast(sa.literal(0.5), sa.Double),
                            sa.extract(
                                "epoch",
                                (sa.func.now() - DwcPkmnTerminalVideos.observed_at),
                            ).op("/")(sa.literal(604800.0)),
                        )
                    ),
                )
            ).desc(),
            DwcPkmnTerminalVideos.id.desc(),
        )
        .limit(sa.literal(30)),
        params,
    )


def update_pkmn_terminal_videos(db: Session, params):
    return db.execute(
        sa.update(DwcPkmnTerminalVideos)
        .values(
            {
                "views": (DwcPkmnTerminalVideos.views + params["view"]),
                "saves": (DwcPkmnTerminalVideos.saves + params["save"]),
                "popularity": (
                    (
                        DwcPkmnTerminalVideos.popularity
                        * sa.func.power(
                            sa.cast(sa.literal(0.5), sa.Double),
                            sa.extract(
                                "epoch",
                                (sa.func.now() - DwcPkmnTerminalVideos.observed_at),
                            ).op("/")(sa.literal(604800.0)),
                        )
                    )
                    + sa.literal(1)
                ),
                "observed_at": sa.func.now(),
            }
        )
        .where(
            sa.and_(
                (DwcPkmnTerminalVideos.gen == params["gen"]),
                (DwcPkmnTerminalVideos.serial == params["serial"]),
            )
        )
        .returning(
            DwcPkmnTerminalVideos.pid,
            DwcPkmnTerminalVideos.header,
            DwcPkmnTerminalVideos.data,
        )
        .execution_options(synchronize_session=False)
    )


def delete_pkmn_trainer_scores(db: Session, params):
    return db.execute(
        sa.delete(DwcPkmnTrainerScores)
        .where(
            DwcPkmnTrainerScores.period.in_(
                sa.select(DwcPkmnTrainerPeriods.id)
                .select_from(DwcPkmnTrainerPeriods)
                .where(
                    sa.and_(
                        (DwcPkmnTrainerPeriods.ends_at <= sa.func.now()),
                        (DwcPkmnTrainerPeriods.id != sa.bindparam("previous")),
                    )
                )
            )
        )
        .execution_options(synchronize_session=False),
        params,
    )


def insert_pkmn_trainer_scores(db: Session, params):
    incoming = pg.insert(DwcPkmnTrainerScores).values(
        {
            "period": sa.bindparam("period"),
            "pid": sa.bindparam("pid"),
            "trainer_class": sa.bindparam("trainer"),
            "birth_month": sa.bindparam("month"),
            "species": sa.bindparam("species"),
            "record_type": sa.bindparam("kind"),
            "score": sa.bindparam("score"),
        }
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["period", "pid", "record_type"],
            set_={
                "trainer_class": incoming.excluded.trainer_class,
                "birth_month": incoming.excluded.birth_month,
                "species": incoming.excluded.species,
                "score": incoming.excluded.score,
            },
        ).execution_options(dml_strategy="orm"),
        params,
    )


def select_pkmn_trainer_scores(db: Session, params):
    return db.execute(
        sa.union_all(
            sa.union_all(
                sa.select(
                    DwcPkmnTrainerScores.period,
                    DwcPkmnTrainerScores.record_type,
                    sa.literal(1).label("dimension"),
                    DwcPkmnTrainerScores.trainer_class.label("id"),
                    sa.func.sum(DwcPkmnTrainerScores.score).label("total"),
                )
                .select_from(DwcPkmnTrainerScores)
                .where(
                    DwcPkmnTrainerScores.period.in_(
                        [sa.bindparam("current"), sa.bindparam("previous")]
                    )
                )
                .group_by(
                    DwcPkmnTrainerScores.period,
                    DwcPkmnTrainerScores.record_type,
                    DwcPkmnTrainerScores.trainer_class,
                ),
                sa.select(
                    DwcPkmnTrainerScores.period,
                    DwcPkmnTrainerScores.record_type,
                    sa.literal(2).label("dimension"),
                    DwcPkmnTrainerScores.birth_month.label("id"),
                    sa.func.sum(DwcPkmnTrainerScores.score).label("total"),
                )
                .select_from(DwcPkmnTrainerScores)
                .where(
                    DwcPkmnTrainerScores.period.in_(
                        [sa.bindparam("current"), sa.bindparam("previous")]
                    )
                )
                .group_by(
                    DwcPkmnTrainerScores.period,
                    DwcPkmnTrainerScores.record_type,
                    DwcPkmnTrainerScores.birth_month,
                ),
            ),
            sa.select(
                DwcPkmnTrainerScores.period,
                DwcPkmnTrainerScores.record_type,
                sa.literal(3).label("dimension"),
                DwcPkmnTrainerScores.species.label("id"),
                sa.func.sum(DwcPkmnTrainerScores.score).label("total"),
            )
            .select_from(DwcPkmnTrainerScores)
            .where(
                DwcPkmnTrainerScores.period.in_(
                    [sa.bindparam("current"), sa.bindparam("previous")]
                )
            )
            .group_by(
                DwcPkmnTrainerScores.period,
                DwcPkmnTrainerScores.record_type,
                DwcPkmnTrainerScores.species,
            ),
        ),
        params,
    )


def select_rankings(db: Session):
    return db.execute(
        sa.select(sa.func.pg_advisory_xact_lock(sa.literal(1735685249), sa.literal(12)))
    )


def select_pkmn_trainer_periods(db: Session):
    return db.execute(
        sa.select(
            DwcPkmnTrainerPeriods.id,
            DwcPkmnTrainerPeriods.record_types,
            (DwcPkmnTrainerPeriods.ends_at > sa.func.now()).label("active"),
        )
        .select_from(DwcPkmnTrainerPeriods)
        .where(DwcPkmnTrainerPeriods.starts_at <= sa.func.now())
        .order_by(DwcPkmnTrainerPeriods.starts_at.desc())
        .limit(sa.literal(2))
    )


def select_pkmn_trainer_scores_rankings(db: Session, params):
    return db.execute(
        sa.select(sa.func.count())
        .select_from(DwcPkmnTrainerScores)
        .where(
            sa.or_(
                (DwcPkmnTrainerScores.period != sa.bindparam("current")),
                (DwcPkmnTrainerScores.pid != sa.bindparam("pid")),
            )
        ),
        params,
    )
