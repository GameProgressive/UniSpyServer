from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.orm import Session

from backends.services.chat.rooms import Room


def select_pt_subscriptions(db: Session, params):
    return db.scalar(
        text("""
        SELECT CASE WHEN :servers THEN server_feature_ids ELSE feature_ids END
        FROM gamespy.pt_subscriptions s JOIN gamespy.users u ON s.user_id=u.id
        WHERE s.user_id=:uid AND NOT u.banned AND NOT u.deleted
          AND (s.expires_at IS NULL OR s.expires_at>now())
    """),
        params,
    )


def insert_arcade_user_files(db: Session, params):
    return db.execute(
        text("""
            INSERT INTO gamespy.arcade_user_files (profile_id,public_path,body)
            VALUES (:pid,:path,:data) ON CONFLICT(public_path)
            DO UPDATE SET body=excluded.body,updated_at=now()
        """),
        params,
    )


def insert_arcade_profile_images(db: Session, params):
    return db.execute(
        text("""
            INSERT INTO gamespy.arcade_profile_images (profile_id,public_path,body)
            VALUES (:pid,:path,:data) ON CONFLICT(public_path)
            DO UPDATE SET body=excluded.body,updated_at=now()
        """),
        params,
    )


def select_arcade_user_files(db: Session, params):
    return db.scalar(
        text("SELECT body FROM gamespy.arcade_user_files WHERE public_path=:path"),
        params,
    )


def select_arcade_profile_images(db: Session, params):
    return db.scalar(
        text("SELECT body FROM gamespy.arcade_profile_images WHERE public_path=:path"),
        params,
    )


def select_crash(db: Session):
    return db.execute(text("SELECT pg_advisory_xact_lock(646513982106)"))


def insert_arcade_crash_reports(db: Session, params):
    return db.execute(
        text("""
        INSERT INTO gamespy.arcade_crash_reports(metadata,content_type,body)
        VALUES (CAST(:meta AS jsonb),:mime,:body)
    """),
        params,
    )


def select_arcade_crash_reports(db: Session):
    return db.execute(
        text("""
        SELECT count(*),coalesce(sum(octet_length(body)),0) FROM gamespy.arcade_crash_reports
    """)
    )


def with_arcade_documents(db: Session, params):
    return db.execute(
        text("""
        WITH latest AS (
            SELECT DISTINCT ON (path) id,path,sha256 FROM gamespy.arcade_documents
            WHERE host=:host AND lower(rtrim(path,'/'))=lower(rtrim(:path,'/'))
              AND md5(query)=md5(:query) AND query=:query
              AND (lower(path)=lower(:path) OR :aliases)
            ORDER BY path,captured_at DESC,id DESC
        ), chosen AS (
            SELECT id FROM latest WHERE path=:path OR (SELECT count(DISTINCT sha256) FROM latest)=1
            ORDER BY (path=:path) DESC,id DESC LIMIT 1
        )
        SELECT body,content_type,cache_control FROM gamespy.arcade_documents JOIN chosen USING(id)
    """),
        params,
    )


def select_arcade_file_publications(db: Session, params):
    return db.scalar(
        text("""
        SELECT m.url FROM gamespy.arcade_file_publications f JOIN gamespy.pt_file_mirrors m
            USING(file_id,gamename) WHERE enabled AND file_id=:file
            ORDER BY lower(gamename),display_order LIMIT 1
    """),
        params,
    )


def select_game_server_caches(db: Session):
    return db.execute(
        text("""
        SELECT lower(game_name) AS game,sum((data->>'numplayers')::bigint) AS players
        FROM gamespy.game_server_caches q WHERE available
          AND update_time>=now()-interval '5 days'
          AND (data->>'numplayers') ~ '^[0-9]{1,9}$'
          AND EXISTS (SELECT 1 FROM gamespy.games g WHERE g.game_name=q.game_name AND NOT g.disabled)
        GROUP BY lower(game_name)
    """)
    )


def with_arcade_arena_endpoints(db: Session, params):
    return db.execute(
        text("""
        WITH targets AS (
            SELECT ladder_id,atlas_game_id,atlas_version,atlas_category FROM gamespy.arcade_arena_endpoints
            JOIN gamespy.arcade_arena_ladders USING (ladder_id)
            WHERE host=:host AND enabled AND ladder_id=ANY(:ids)
        ), standings AS (
            SELECT ladder_id,rank() OVER(PARTITION BY ladder_id ORDER BY rating DESC,wins DESC) AS rank,
                owner_profileid=:profile OR EXISTS (
                    SELECT 1 FROM gamespy.arcade_arena_members m
                    WHERE m.team_id=t.team_id AND m.profileid=:profile
                ) AS member
            FROM gamespy.arcade_arena_teams t JOIN targets USING (ladder_id)
            WHERE atlas_game_id IS NULL
            UNION ALL
            SELECT ladder_id,rank() OVER(PARTITION BY ladder_id ORDER BY rating DESC,wins DESC),
                owner_id=:profile
            FROM targets JOIN gamespy.atlas_statistics ON game_id=atlas_game_id
            AND version=atlas_version AND category=atlas_category AND scope='Player'
        )
        SELECT ladder_id,count(rank) AS teams,min(rank) FILTER (WHERE member) AS place,
               count(rank) FILTER (WHERE member) AS matches
        FROM targets LEFT JOIN standings USING (ladder_id) GROUP BY ladder_id
    """),
        params,
    )


def select_atlas_statistics(db: Session, params):
    return db.execute(
        text("""
        SELECT category,rating,place FROM (
            SELECT category,owner_id,rating,
                   rank() OVER(PARTITION BY category ORDER BY rating DESC,wins DESC) AS place
            FROM gamespy.atlas_statistics
            WHERE game_id=:game AND version=5 AND scope='Player'
              AND category IN ('Ranked_1v1','Ranked_2v2')
        ) AS ranked WHERE owner_id=:pid
    """),
        params,
    )


def select_profiles(db: Session, params):
    return db.scalar(
        text("""
        SELECT 1 FROM gamespy.profiles p JOIN gamespy.users u ON p.user_id=u.id
        WHERE p.id=:profile AND NOT u.deleted AND NOT u.banned
    """),
        params,
    )


def select_games(db: Session):
    return db.scalars(
        text("""
        SELECT game_id FROM gamespy.games WHERE game_name='redalert3pc' AND NOT disabled LIMIT 2
    """)
    )


def select_users(db: Session, params):
    return db.execute(
        text("""
        SELECT u.id,u.password FROM gamespy.users u JOIN gamespy.profiles p ON p.user_id=u.id
        WHERE p.id=:pid AND NOT u.deleted AND NOT u.banned
    """),
        params,
    )


def select_pt_subscriptions_command(db: Session, params):
    return db.scalar(
        text("""
            SELECT 1 FROM gamespy.pt_subscriptions s JOIN gamespy.profiles p ON p.user_id=s.user_id
            WHERE p.id=:pid AND (expires_at IS NULL OR expires_at>now())
              AND 'arcade.user_rooms.create'=ANY(capabilities)
        """),
        params,
    )


@dataclass
class ChatClubStore:
    db: Session
    owner: int

    def lock(self) -> None:
        self.db.execute(text("SELECT pg_advisory_xact_lock(646513982107)"))

    def count(self) -> int:
        return self.db.execute(
            text("SELECT count(*) FROM common.arcade_chatclubs WHERE profile_id=:pid"),
            {"pid": self.owner},
        ).scalar_one()

    def owned(self, channel: str) -> Room | None:
        row = self.db.execute(
            text("""
            SELECT channel,title,private_password FROM common.arcade_chatclubs
            WHERE profile_id=:pid AND lower(channel)=lower(:channel) FOR UPDATE
        """),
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
                text("""
            SELECT 1 FROM common.arcade_chatclubs WHERE channel<>:channel AND
            lower(split_part(title,'|',1))=lower(split_part(:title,'|',1))
        """),
                {"title": title, "channel": excluding},
            )
        )

    def insert(self, title: str, secret: bytes | None) -> str:
        return self.db.execute(
            text("""
            INSERT INTO common.arcade_chatclubs(profile_id,title,private_password)
            VALUES (:pid,:title,:secret) RETURNING channel
        """),
            {"pid": self.owner, "title": title, "secret": secret},
        ).scalar_one()

    def update(self, channel: str, title: str, secret: bytes | None) -> None:
        self.db.execute(
            text("""
            UPDATE common.arcade_chatclubs SET title=:title,private_password=:secret
            WHERE profile_id=:pid AND channel=:channel
        """),
            {"pid": self.owner, "channel": channel, "title": title, "secret": secret},
        )

    def delete(self, channel: str) -> None:
        self.db.execute(
            text("""
            DELETE FROM common.arcade_chatclubs WHERE profile_id=:pid AND channel=:channel
        """),
            {"pid": self.owner, "channel": channel},
        )


def select_arcade_service_files(db: Session, params):
    return db.execute(
        text("""
        SELECT s.*,CASE WHEN :files THEN (
            SELECT jsonb_agg(jsonb_build_object('name',f.name,'mandatory',f.mandatory,
                   'download_time',f.download_time,'md5',f.md5,'size',octet_length(f.body))
                   ORDER BY f.display_order,f.name)
            FROM gamespy.arcade_service_files f WHERE f.service_key=s.key
        ) END AS files FROM gamespy.arcade_services s
        WHERE enabled AND (:key='' OR lower(key)=lower(:key)) ORDER BY s.key
    """),
        params,
    )


def select_arcade_services(db: Session, params):
    return db.execute(
        text("""
        SELECT f.body,f.content_type FROM gamespy.arcade_services s
        JOIN gamespy.arcade_service_files f ON f.service_key=s.key
        WHERE s.enabled AND lower(s.key)=lower(:key) AND lower(f.name)=lower(:name)
          AND (:version=-1 OR s.file_set_version=:version)
    """),
        params,
    )
