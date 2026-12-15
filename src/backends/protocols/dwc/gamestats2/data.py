"""PostgreSQL storage for the DWC GameStats2 service."""

import hmac
from collections.abc import Iterator

from sqlalchemy import text
from sqlalchemy.orm import Session

from core.contracts.dwc.rankings import (
    UINT32_MAX,
    Mode,
    Query,
    Ranking,
    TitleKey,
    Upload,
)


def lookup(db: Session, title: str) -> TitleKey | None:
    key = db.scalar(
        text(
            "SELECT ranking_key FROM dwc.gamestats2_titles WHERE lower(gamename) = :title AND enabled"
        ),
        {"title": title},
    )
    return TitleKey.parse(key) if key is not None else None


def issue(
    db: Session, title: str, endpoint: str, pid: int, digest: str, now: int, ttl: int
) -> bool:
    # Serialize issuers at the capacity boundary without blocking consumers.
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtext('dwc.gamestats2_challenges'))")
    )
    db.execute(
        text("DELETE FROM dwc.gamestats2_challenges WHERE expires_at < :now"),
        {"now": now},
    )
    return (
        db.scalar(
            text("""
        INSERT INTO dwc.gamestats2_challenges (title, endpoint, pid, expected_hash, expires_at)
        SELECT :title, :endpoint, :pid, :digest, :expiry
        WHERE (SELECT count(*) FROM dwc.gamestats2_challenges) < 16384 OR EXISTS (
            SELECT FROM dwc.gamestats2_challenges
            WHERE title = :title AND endpoint = :endpoint AND pid = :pid
        )
        ON CONFLICT (title, endpoint, pid) DO UPDATE
        SET expected_hash = EXCLUDED.expected_hash, expires_at = EXCLUDED.expires_at
        RETURNING true
    """),
            {
                "title": title,
                "endpoint": endpoint,
                "pid": pid,
                "digest": digest,
                "expiry": now + ttl,
            },
        )
        is True
    )


def consume(
    db: Session, title: str, endpoint: str, pid: int, digest: str, now: int
) -> bool:
    # Failed proofs consume the challenge as well. Only one concurrent DELETE
    # can return the row, even when the clients reach different workers.
    row = db.execute(
        text("""
        DELETE FROM dwc.gamestats2_challenges
        WHERE title = :title AND endpoint = :endpoint AND pid = :pid
        RETURNING expected_hash, expires_at
    """),
        {"title": title, "endpoint": endpoint, "pid": pid},
    ).first()
    return bool(
        row is not None
        and row.expires_at >= now
        and hmac.compare_digest(row.expected_hash.encode(), digest.lower().encode())
    )


def banned(db: Session, title: str, pid: int, region: int) -> bool:
    return bool(
        db.scalar(
            text("""
        SELECT EXISTS (
            SELECT FROM dwc.gamestats2_bans
            WHERE title = :title AND pid = :pid AND (region_mask & :region) <> 0
        )
    """),
            {"title": title, "pid": pid, "region": region},
        )
    )


def upload(db: Session, title: str, pid: int, score: Upload, now: int) -> None:
    db.execute(
        text("""
        INSERT INTO dwc.gamestats2_rankings
            (title, pid, category, region, score, data, updated_at)
        VALUES (:title, :pid, :category, :region, :score, :data, :now)
        ON CONFLICT (title, pid, category) DO UPDATE SET
            region = EXCLUDED.region, score = EXCLUDED.score,
            data = EXCLUDED.data, updated_at = EXCLUDED.updated_at
    """),
        {"title": title, "pid": pid, "now": now, **score._asdict()},
    )


# Query totals, own placement and the limited result set in a single snapshot.
# Exclude payloads from the ranking sort. A player's own score stays visible
# outside the time window and determines the center of the near modes.
_READ = text("""
    WITH mine AS (
        SELECT coalesce((
            SELECT score FROM dwc.gamestats2_rankings
            WHERE title = :title AND category = :category
              AND pid = :pid AND (region & :region) <> 0
        ), 0)::bigint AS own_score
    ), visible AS (
        SELECT r.pid, r.score FROM dwc.gamestats2_rankings r
        WHERE r.title = :title AND r.category = :category
          AND (r.region & :region) <> 0 AND r.updated_at >= :since
          AND NOT EXISTS (
              SELECT FROM dwc.gamestats2_bans b WHERE b.title = r.title
              AND b.pid = r.pid AND (b.region_mask & r.region) <> 0
          )
    ), candidates AS (
        SELECT pid, score, own_score FROM visible CROSS JOIN mine
        WHERE CASE :mode
            WHEN 2 THEN pid <> :pid
            WHEN 3 THEN pid = ANY(CAST(:friends AS bigint[]))
            WHEN 4 THEN pid <> :pid AND score >= own_score
            WHEN 5 THEN pid <> :pid AND score <= own_score
            ELSE true END
    ), selected AS (
        SELECT pid FROM candidates
        ORDER BY CASE
            WHEN :mode = 2 THEN abs(score - own_score)
            WHEN :mode = 4 THEN score
            WHEN :mode = 5 OR :descending THEN -score::bigint
            ELSE score END, pid
        LIMIT :row_limit
    ), summary AS (
        SELECT (SELECT count(*) FROM candidates) AS total,
               (SELECT 1 + count(*) FROM visible CROSS JOIN mine
                WHERE CASE WHEN :descending THEN score > own_score
                           ELSE score < own_score END) AS placement
    ), requested AS (
        SELECT CAST(:pid AS bigint) AS pid, true AS own WHERE :mode <> 1
        UNION ALL
        SELECT pid, false AS own FROM selected
    )
    SELECT summary.total, summary.placement, requested.own,
           r.pid, r.region, r.score, r.data, r.updated_at
    FROM summary LEFT JOIN requested ON true
    LEFT JOIN dwc.gamestats2_rankings r
        ON r.title = :title AND r.category = :category AND r.pid = requested.pid
        AND (r.region & :region) <> 0
    ORDER BY requested.own DESC,
        CASE WHEN :descending THEN -r.score::bigint ELSE r.score END, r.pid
""")


def read(
    db: Session, title: str, pid: int, query: Query, now: int
) -> tuple[int, list[Ranking]]:
    rows = db.execute(
        _READ,
        {
            "title": title,
            "pid": pid,
            "category": query.category,
            "region": query.region,
            "mode": int(query.mode),
            "friends": query.friends,
            "descending": query.descending,
            "row_limit": query.limit if query.mode == Mode.TOP else query.limit - 1,
            "since": now - 60 * query.since_minutes if query.since_minutes else 0,
        },
    ).all()
    result = []
    for row in rows:
        if row.pid is not None:
            result.append(
                Ranking(
                    row.placement if row.own else 0,
                    row.pid,
                    row.score,
                    row.region,
                    row.updated_at,
                    bytes(row.data),
                )
            )
        elif row.own and query.mode != Mode.ORDER:
            # Near and friends replies must start with the requester even if
            # that profile has never uploaded a score.
            result.append(Ranking(1, pid, 0, UINT32_MAX, now, b""))
    return rows[0].total, result


def export(
    db: Session,
    title: str,
    descending: bool,
    region: int,
    pid: int | None,
    category: int | None,
    limit: int,
    since: int,
) -> Iterator[tuple[int, Ranking]]:
    rows = db.execute(
        text("""
        SELECT pid, category, region, updated_at, score, data
        FROM dwc.gamestats2_rankings r
        WHERE r.title = :title AND (r.region & :region) <> 0
          AND (CAST(:pid AS bigint) IS NULL OR r.pid = :pid)
          AND (CAST(:category AS integer) IS NULL OR r.category = :category)
          AND r.updated_at >= :since
          AND NOT EXISTS (
              SELECT FROM dwc.gamestats2_bans b WHERE b.title = r.title
              AND b.pid = r.pid AND (b.region_mask & r.region) <> 0
          )
        ORDER BY CASE WHEN :descending THEN -r.score::bigint ELSE r.score END,
                 r.pid, r.category
        LIMIT :limit
    """),
        {
            "title": title,
            "descending": descending,
            "region": region,
            "pid": pid,
            "category": category,
            "since": since,
            "limit": limit,
        },
    )
    for row in rows:
        yield (
            row.category,
            Ranking(0, row.pid, row.score, row.region, row.updated_at, bytes(row.data)),
        )
