from dataclasses import dataclass

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.atlas import AtlasStatistic
from backends.library.database.gamespy import Games, GameServerCaches, Profiles, Users
from backends.library.database.protocols.common import CommonArcadeChatclubs
from backends.library.database.protocols.gamespy import (
    GamespyArcadeArenaEndpoints,
    GamespyArcadeArenaLadders,
    GamespyArcadeArenaMembers,
    GamespyArcadeArenaTeams,
    GamespyArcadeCrashReports,
    GamespyArcadeDocuments,
    GamespyArcadeFilePublications,
    GamespyArcadeProfileImages,
    GamespyArcadeServiceFiles,
    GamespyArcadeServices,
    GamespyArcadeUserFiles,
    GamespyPtFileMirrors,
    GamespyPtSubscriptions,
)
from backends.services.chat.rooms import Room


def select_pt_subscriptions(db: Session, params):
    return db.scalar(
        sa.select(
            sa.case(
                (sa.bindparam("servers"), GamespyPtSubscriptions.server_feature_ids),
                else_=GamespyPtSubscriptions.feature_ids,
            )
        )
        .select_from(
            sa.join(
                GamespyPtSubscriptions,
                Users,
                (GamespyPtSubscriptions.user_id == Users.id),
            )
        )
        .where(
            sa.and_(
                (GamespyPtSubscriptions.user_id == sa.bindparam("uid")),
                sa.not_(Users.banned),
                sa.not_(Users.deleted),
                sa.or_(
                    GamespyPtSubscriptions.expires_at.is_(None),
                    (GamespyPtSubscriptions.expires_at > sa.func.now()),
                ),
            )
        ),
        params,
    )


def insert_arcade_user_files(db: Session, params):
    incoming = pg.insert(GamespyArcadeUserFiles).values(
        {
            "profile_id": sa.bindparam("pid"),
            "public_path": sa.bindparam("path"),
            "body": sa.bindparam("data"),
        }
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["public_path"],
            set_={"body": incoming.excluded.body, "updated_at": sa.func.now()},
        ).execution_options(dml_strategy="orm"),
        params,
    )


def insert_arcade_profile_images(db: Session, params):
    incoming = pg.insert(GamespyArcadeProfileImages).values(
        {
            "profile_id": sa.bindparam("pid"),
            "public_path": sa.bindparam("path"),
            "body": sa.bindparam("data"),
        }
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["public_path"],
            set_={"body": incoming.excluded.body, "updated_at": sa.func.now()},
        ).execution_options(dml_strategy="orm"),
        params,
    )


def select_arcade_user_files(db: Session, params):
    return db.scalar(
        sa.select(GamespyArcadeUserFiles.body)
        .select_from(GamespyArcadeUserFiles)
        .where(GamespyArcadeUserFiles.public_path == sa.bindparam("path")),
        params,
    )


def select_arcade_profile_images(db: Session, params):
    return db.scalar(
        sa.select(GamespyArcadeProfileImages.body)
        .select_from(GamespyArcadeProfileImages)
        .where(GamespyArcadeProfileImages.public_path == sa.bindparam("path")),
        params,
    )


def select_crash(db: Session):
    return db.execute(
        sa.select(sa.func.pg_advisory_xact_lock(sa.literal(646513982106)))
    )


def insert_arcade_crash_reports(db: Session, params):
    return db.execute(
        pg.insert(GamespyArcadeCrashReports)
        .values(
            {
                "metadata": sa.cast(
                    sa.type_coerce(sa.bindparam("meta"), sa.Text), pg.JSONB
                ),
                "content_type": sa.bindparam("mime"),
                "body": sa.bindparam("body"),
            }
        )
        .execution_options(dml_strategy="orm"),
        params,
    )


def select_arcade_crash_reports(db: Session):
    return db.execute(
        sa.select(
            sa.func.count(),
            sa.func.coalesce(
                sa.func.sum(sa.func.octet_length(GamespyArcadeCrashReports.body)),
                sa.literal(0),
            ),
        ).select_from(GamespyArcadeCrashReports)
    )


def with_arcade_documents(db: Session, params):
    latest_cte = (
        sa.select(
            GamespyArcadeDocuments.id,
            GamespyArcadeDocuments.path,
            GamespyArcadeDocuments.sha256,
        )
        .select_from(GamespyArcadeDocuments)
        .distinct(GamespyArcadeDocuments.path)
        .where(
            sa.and_(
                (GamespyArcadeDocuments.host == sa.bindparam("host")),
                (
                    sa.func.lower(
                        sa.func.rtrim(GamespyArcadeDocuments.path, sa.literal("/"))
                    )
                    == sa.func.lower(
                        sa.func.rtrim(sa.bindparam("path"), sa.literal("/"))
                    )
                ),
                (
                    sa.func.md5(GamespyArcadeDocuments.query)
                    == sa.func.md5(sa.bindparam("query"))
                ),
                (GamespyArcadeDocuments.query == sa.bindparam("query")),
                sa.or_(
                    (
                        sa.func.lower(GamespyArcadeDocuments.path)
                        == sa.func.lower(sa.bindparam("path"))
                    ),
                    sa.bindparam("aliases"),
                ),
            )
        )
        .order_by(
            GamespyArcadeDocuments.path,
            GamespyArcadeDocuments.captured_at.desc(),
            GamespyArcadeDocuments.id.desc(),
        )
        .cte("latest")
    )
    chosen_cte = (
        sa.select(latest_cte.c.id)
        .select_from(latest_cte)
        .where(
            sa.or_(
                (latest_cte.c.path == sa.bindparam("path")),
                (
                    sa.select(sa.func.count(sa.distinct(latest_cte.c.sha256)))
                    .select_from(latest_cte)
                    .scalar_subquery()
                    == sa.literal(1)
                ),
            )
        )
        .order_by(
            (latest_cte.c.path == sa.bindparam("path")).desc(), latest_cte.c.id.desc()
        )
        .limit(sa.literal(1))
        .cte("chosen")
    )
    return db.execute(
        sa.select(
            GamespyArcadeDocuments.body,
            GamespyArcadeDocuments.content_type,
            GamespyArcadeDocuments.cache_control,
        ).select_from(
            sa.join(
                GamespyArcadeDocuments,
                chosen_cte,
                GamespyArcadeDocuments.id == chosen_cte.c.id,
            )
        ),
        params,
    )


def select_arcade_file_publications(db: Session, params):
    return db.scalar(
        sa.select(GamespyPtFileMirrors.url)
        .select_from(
            sa.join(
                GamespyArcadeFilePublications,
                GamespyPtFileMirrors,
                sa.and_(
                    GamespyArcadeFilePublications.file_id
                    == GamespyPtFileMirrors.file_id,
                    GamespyArcadeFilePublications.gamename
                    == GamespyPtFileMirrors.gamename,
                ),
            )
        )
        .where(
            sa.and_(
                GamespyArcadeFilePublications.enabled,
                (GamespyArcadeFilePublications.file_id == sa.bindparam("file")),
            )
        )
        .order_by(
            sa.func.lower(GamespyArcadeFilePublications.gamename),
            GamespyPtFileMirrors.display_order,
        )
        .limit(sa.literal(1)),
        params,
    )


def select_game_server_caches(db: Session):
    return db.execute(
        sa.select(
            sa.func.lower(GameServerCaches.game_name).label("game"),
            sa.func.sum(
                sa.cast(
                    GameServerCaches.data.op("->>", return_type=sa.Text)(
                        sa.literal("numplayers")
                    ),
                    sa.BigInteger,
                )
            ).label("players"),
        )
        .select_from(GameServerCaches)
        .where(
            sa.and_(
                GameServerCaches.available.is_(True),
                (
                    GameServerCaches.update_time
                    >= (sa.func.now() - sa.cast(sa.literal("5 days"), pg.INTERVAL))
                ),
                GameServerCaches.data.op("->>", return_type=sa.Text)(
                    sa.literal("numplayers")
                ).op("~")(sa.literal("^[0-9]{1,9}$")),
                sa.select(sa.literal(1))
                .select_from(Games)
                .where(
                    sa.and_(
                        (Games.game_name == GameServerCaches.game_name),
                        sa.not_(Games.disabled),
                    )
                )
                .exists(),
            )
        )
        .group_by(sa.func.lower(GameServerCaches.game_name))
    )


def with_arcade_arena_endpoints(db: Session, params):
    targets_cte = (
        sa.select(
            GamespyArcadeArenaEndpoints.ladder_id,
            GamespyArcadeArenaEndpoints.atlas_game_id,
            GamespyArcadeArenaEndpoints.atlas_version,
            GamespyArcadeArenaEndpoints.atlas_category,
        )
        .select_from(
            sa.join(
                GamespyArcadeArenaEndpoints,
                GamespyArcadeArenaLadders,
                GamespyArcadeArenaEndpoints.ladder_id
                == GamespyArcadeArenaLadders.ladder_id,
            )
        )
        .where(
            sa.and_(
                (GamespyArcadeArenaEndpoints.host == sa.bindparam("host")),
                GamespyArcadeArenaLadders.enabled,
                (GamespyArcadeArenaEndpoints.ladder_id == sa.any_(sa.bindparam("ids"))),
            )
        )
        .cte("targets")
    )
    standings_cte = sa.union_all(
        sa.select(
            GamespyArcadeArenaTeams.ladder_id,
            sa.func.rank()
            .over(
                partition_by=[GamespyArcadeArenaTeams.ladder_id],
                order_by=[
                    GamespyArcadeArenaTeams.rating.desc(),
                    GamespyArcadeArenaTeams.wins.desc(),
                ],
            )
            .label("rank"),
            sa.or_(
                (GamespyArcadeArenaTeams.owner_profileid == sa.bindparam("profile")),
                sa.select(sa.literal(1))
                .select_from(GamespyArcadeArenaMembers)
                .where(
                    sa.and_(
                        (
                            GamespyArcadeArenaMembers.team_id
                            == GamespyArcadeArenaTeams.team_id
                        ),
                        (
                            GamespyArcadeArenaMembers.profileid
                            == sa.bindparam("profile")
                        ),
                    )
                )
                .exists(),
            ).label("member"),
        )
        .select_from(
            sa.join(
                GamespyArcadeArenaTeams,
                targets_cte,
                GamespyArcadeArenaTeams.ladder_id == targets_cte.c.ladder_id,
            )
        )
        .where(targets_cte.c.atlas_game_id.is_(None)),
        sa.select(
            targets_cte.c.ladder_id,
            sa.func.rank().over(
                partition_by=[targets_cte.c.ladder_id],
                order_by=[AtlasStatistic.rating.desc(), AtlasStatistic.wins.desc()],
            ),
            (AtlasStatistic.owner_id == sa.bindparam("profile")),
        ).select_from(
            sa.join(
                targets_cte,
                AtlasStatistic,
                sa.and_(
                    (AtlasStatistic.game_id == targets_cte.c.atlas_game_id),
                    (AtlasStatistic.version == targets_cte.c.atlas_version),
                    (AtlasStatistic.category == targets_cte.c.atlas_category),
                    (AtlasStatistic.scope == sa.literal("Player")),
                ),
            )
        ),
    ).cte("standings")
    return db.execute(
        sa.select(
            targets_cte.c.ladder_id,
            sa.func.count(standings_cte.c.rank).label("teams"),
            sa.func.min(standings_cte.c.rank)
            .filter(standings_cte.c.member)
            .label("place"),
            sa.func.count(standings_cte.c.rank)
            .filter(standings_cte.c.member)
            .label("matches"),
        )
        .select_from(
            sa.join(
                targets_cte,
                standings_cte,
                targets_cte.c.ladder_id == standings_cte.c.ladder_id,
                isouter=True,
            )
        )
        .group_by(targets_cte.c.ladder_id),
        params,
    )


def select_atlas_statistics(db: Session, params):
    ranked = (
        sa.select(
            AtlasStatistic.category,
            AtlasStatistic.owner_id,
            AtlasStatistic.rating,
            sa.func.rank()
            .over(
                partition_by=[AtlasStatistic.category],
                order_by=[AtlasStatistic.rating.desc(), AtlasStatistic.wins.desc()],
            )
            .label("place"),
        )
        .select_from(AtlasStatistic)
        .where(
            sa.and_(
                (AtlasStatistic.game_id == sa.bindparam("game")),
                (AtlasStatistic.version == sa.literal(5)),
                (AtlasStatistic.scope == sa.literal("Player")),
                AtlasStatistic.category.in_(
                    [sa.literal("Ranked_1v1"), sa.literal("Ranked_2v2")]
                ),
            )
        )
        .subquery("ranked")
    )
    return db.execute(
        sa.select(ranked.c.category, ranked.c.rating, ranked.c.place)
        .select_from(ranked)
        .where(ranked.c.owner_id == sa.bindparam("pid")),
        params,
    )


def select_profiles(db: Session, params):
    return db.scalar(
        sa.select(sa.literal(1))
        .select_from(sa.join(Profiles, Users, (Profiles.user_id == Users.id)))
        .where(
            sa.and_(
                (Profiles.id == sa.bindparam("profile")),
                sa.not_(Users.deleted),
                sa.not_(Users.banned),
            )
        ),
        params,
    )


def select_games(db: Session):
    return db.scalars(
        sa.select(Games.game_id)
        .select_from(Games)
        .where(
            sa.and_(
                (Games.game_name == sa.literal("redalert3pc")), sa.not_(Games.disabled)
            )
        )
        .limit(sa.literal(2))
    )


def select_users(db: Session, params):
    return db.execute(
        sa.select(Users.id, Users.account_grant)
        .select_from(sa.join(Users, Profiles, (Profiles.user_id == Users.id)))
        .where(
            sa.and_(
                (Profiles.id == sa.bindparam("pid")),
                sa.not_(Users.deleted),
                sa.not_(Users.banned),
            )
        ),
        params,
    )


def select_pt_subscriptions_command(db: Session, params):
    return db.scalar(
        sa.select(sa.literal(1))
        .select_from(
            sa.join(
                GamespyPtSubscriptions,
                Profiles,
                (Profiles.user_id == GamespyPtSubscriptions.user_id),
            )
        )
        .where(
            sa.and_(
                (Profiles.id == sa.bindparam("pid")),
                sa.or_(
                    GamespyPtSubscriptions.expires_at.is_(None),
                    (GamespyPtSubscriptions.expires_at > sa.func.now()),
                ),
                (
                    sa.literal("arcade.user_rooms.create")
                    == sa.any_(GamespyPtSubscriptions.capabilities)
                ),
            )
        ),
        params,
    )


@dataclass
class ChatClubStore:
    db: Session
    owner: int

    def lock(self) -> None:
        self.db.execute(
            sa.select(sa.func.pg_advisory_xact_lock(sa.literal(646513982107)))
        )

    def count(self) -> int:
        return self.db.execute(
            sa.select(sa.func.count())
            .select_from(CommonArcadeChatclubs)
            .where(CommonArcadeChatclubs.profile_id == sa.bindparam("pid")),
            {"pid": self.owner},
        ).scalar_one()

    def owned(self, channel: str) -> Room | None:
        row = self.db.execute(
            sa.select(
                CommonArcadeChatclubs.channel,
                CommonArcadeChatclubs.title,
                CommonArcadeChatclubs.private_password,
            )
            .select_from(CommonArcadeChatclubs)
            .where(
                sa.and_(
                    (CommonArcadeChatclubs.profile_id == sa.bindparam("pid")),
                    (
                        sa.func.lower(CommonArcadeChatclubs.channel)
                        == sa.func.lower(sa.bindparam("channel"))
                    ),
                )
            )
            .with_for_update(),
            {"pid": self.owner, "channel": channel},
        ).first()
        return (
            Room(
                row.channel,
                row.title,
                bytes(row.private_password) if row.private_password else None,
            )
            if row
            else None
        )

    def title_taken(self, title: str, excluding: str) -> bool:
        return bool(
            self.db.scalar(
                sa.select(sa.literal(1))
                .select_from(CommonArcadeChatclubs)
                .where(
                    sa.and_(
                        (CommonArcadeChatclubs.channel != sa.bindparam("channel")),
                        (
                            sa.func.lower(
                                sa.func.split_part(
                                    CommonArcadeChatclubs.title,
                                    sa.literal("|"),
                                    sa.literal(1),
                                )
                            )
                            == sa.func.lower(
                                sa.func.split_part(
                                    sa.bindparam("title"),
                                    sa.literal("|"),
                                    sa.literal(1),
                                )
                            )
                        ),
                    )
                ),
                {"title": title, "channel": excluding},
            )
        )

    def insert(self, title: str, secret: bytes | None) -> str:
        return self.db.execute(
            pg.insert(CommonArcadeChatclubs)
            .values(
                {
                    "profile_id": sa.bindparam("pid"),
                    "title": sa.bindparam("title"),
                    "private_password": sa.bindparam("secret"),
                }
            )
            .returning(CommonArcadeChatclubs.channel)
            .execution_options(dml_strategy="orm"),
            {"pid": self.owner, "title": title, "secret": secret},
        ).scalar_one()

    def update(self, channel: str, title: str, secret: bytes | None) -> None:
        self.db.execute(
            sa.update(CommonArcadeChatclubs)
            .values(
                {
                    "title": sa.bindparam("p_title"),
                    "private_password": sa.bindparam("p_secret"),
                }
            )
            .where(
                sa.and_(
                    (CommonArcadeChatclubs.profile_id == sa.bindparam("p_pid")),
                    (CommonArcadeChatclubs.channel == sa.bindparam("p_channel")),
                )
            )
            .execution_options(synchronize_session=False),
            {
                f"p_{k}": v
                for k, v in {
                    "pid": self.owner,
                    "channel": channel,
                    "title": title,
                    "secret": secret,
                }.items()
            },
        )

    def delete(self, channel: str) -> None:
        self.db.execute(
            sa.delete(CommonArcadeChatclubs)
            .where(
                sa.and_(
                    (CommonArcadeChatclubs.profile_id == sa.bindparam("pid")),
                    (CommonArcadeChatclubs.channel == sa.bindparam("channel")),
                )
            )
            .execution_options(synchronize_session=False),
            {"pid": self.owner, "channel": channel},
        )


def select_arcade_service_files(db: Session, params):
    return db.execute(
        sa.select(
            GamespyArcadeServices.key,
            GamespyArcadeServices.enabled,
            GamespyArcadeServices.product_ids,
            GamespyArcadeServices.distribution_ids,
            GamespyArcadeServices.feature_ids,
            GamespyArcadeServices.detection_modified,
            GamespyArcadeServices.definition_modified,
            GamespyArcadeServices.files_modified,
            GamespyArcadeServices.detection,
            GamespyArcadeServices.definition,
            GamespyArcadeServices.file_set_version,
            sa.case(
                (
                    sa.bindparam("files"),
                    sa.select(
                        sa.func.jsonb_agg(
                            pg.aggregate_order_by(
                                sa.func.jsonb_build_object(
                                    sa.literal("name"),
                                    GamespyArcadeServiceFiles.name,
                                    sa.literal("mandatory"),
                                    GamespyArcadeServiceFiles.mandatory,
                                    sa.literal("download_time"),
                                    GamespyArcadeServiceFiles.download_time,
                                    sa.literal("md5"),
                                    GamespyArcadeServiceFiles.md5,
                                    sa.literal("size"),
                                    sa.func.octet_length(
                                        GamespyArcadeServiceFiles.body
                                    ),
                                ),
                                GamespyArcadeServiceFiles.display_order,
                                GamespyArcadeServiceFiles.name,
                            )
                        )
                    )
                    .select_from(GamespyArcadeServiceFiles)
                    .where(
                        GamespyArcadeServiceFiles.service_key
                        == GamespyArcadeServices.key
                    )
                    .scalar_subquery(),
                )
            ).label("files"),
        )
        .select_from(GamespyArcadeServices)
        .where(
            sa.and_(
                GamespyArcadeServices.enabled,
                sa.or_(
                    (sa.bindparam("key") == sa.literal("")),
                    (
                        sa.func.lower(GamespyArcadeServices.key)
                        == sa.func.lower(sa.bindparam("key"))
                    ),
                ),
            )
        )
        .order_by(GamespyArcadeServices.key),
        params,
    )


def select_arcade_services(db: Session, params):
    return db.execute(
        sa.select(
            GamespyArcadeServiceFiles.body, GamespyArcadeServiceFiles.content_type
        )
        .select_from(
            sa.join(
                GamespyArcadeServices,
                GamespyArcadeServiceFiles,
                (GamespyArcadeServiceFiles.service_key == GamespyArcadeServices.key),
            )
        )
        .where(
            sa.and_(
                GamespyArcadeServices.enabled,
                (
                    sa.func.lower(GamespyArcadeServices.key)
                    == sa.func.lower(sa.bindparam("key"))
                ),
                (
                    sa.func.lower(GamespyArcadeServiceFiles.name)
                    == sa.func.lower(sa.bindparam("name"))
                ),
                sa.or_(
                    (sa.bindparam("version") == sa.literal(-1)),
                    (GamespyArcadeServices.file_set_version == sa.bindparam("version")),
                ),
            )
        ),
        params,
    )
