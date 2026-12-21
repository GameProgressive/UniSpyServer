"""One authoritative score per match. All writes use the submission transaction."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backends.library.database.atlas import AtlasStatistic as Stat
from backends.library.database.gamespy import AtlasConnection, AtlasSession, Games
from core.contracts.web_services.altas.report import (
    Report,
    report_model,
    decode_snapshot,
)

from . import atlas_elo, atlas_rules
from .atlas_operations import FIELDS


def _sides(
    report: Report, derive: bool = False
) -> tuple[list[UUID], list[UUID]] | None:
    """Resolve a duel or two even teams. Unresolved results never change Elo."""
    if not report.relative or any(
        player.result > 2 for player in report.players.values()
    ):
        return None
    sides: dict[int, list[UUID]] = {}
    if report.teams:
        for cid, player in report.players.items():
            if report.teams[player.team][0] != player.result:
                raise ValueError("Conflicting player and team results")
            sides.setdefault(player.team, []).append(cid)
    elif len(report.players) == 2:
        sides = {i: [cid] for i, cid in enumerate(report.players)}
    elif derive and len(report.players) >= 4:
        # The RA3 ranked 2v2 SDK may omit the team section and team identifiers.
        for cid, player in report.players.items():
            if player.team != 0 or player.result == 2:
                return None
            sides.setdefault(player.result, []).append(cid)
    if len(sides) != 2:
        return None
    left, right = sides.values()
    if len(left) != len(right):
        return None
    if (report.players[left[0]].result, report.players[right[0]].result) not in (
        (0, 1),
        (1, 0),
        (2, 2),
    ):
        raise ValueError("Conflicting match results")
    return left, right


def _record(
    db: Session,
    game: int,
    report: Report,
    owners: dict[UUID, int],
    category: str,
    rate: bool,
    policy: atlas_rules.Policy | None = None,
) -> None:
    outcomes: dict[tuple[str, int], int | None] = {("Game", 0): None}
    for cid, player in report.players.items():
        outcomes["Player", owners[cid]] = player.result
    for tid, (result, _) in report.teams.items():
        outcomes["Team", tid] = result

    # Lock the counters in a consistent order even when two matches arrive at
    # the same instant with different roster orders. Do not read stale ratings.
    identities = [
        {
            "game_id": game,
            "version": report.version,
            "category": category,
            "scope": scope,
            "owner_id": owner,
            "rating": policy.initial if policy and scope == "Player" else 1000,
        }
        for scope, owner in sorted(outcomes)
    ]
    db.execute(insert(Stat).values(identities).on_conflict_do_nothing())
    rows = db.scalars(
        select(Stat)
        .where(
            Stat.game_id == game,
            Stat.version == report.version,
            Stat.category == category,
            ((Stat.scope == "Game") & (Stat.owner_id == 0))
            | ((Stat.scope == "Player") & Stat.owner_id.in_(owners.values()))
            | ((Stat.scope == "Team") & Stat.owner_id.in_(report.teams.keys())),
        )
        .order_by(Stat.scope, Stat.owner_id)
        .with_for_update()
    )
    players: dict[int, Stat] = {}
    prior_games: dict[int, int] = {}
    player_values = {
        owners[cid]: player.values for cid, player in report.players.items()
    }
    for stat in rows:
        current = (
            {field: getattr(stat, field) for field in FIELDS.values()}
            if policy and policy.counters
            else {}
        )
        if stat.scope == "Player":
            prior_games[stat.owner_id] = stat.played
            players[stat.owner_id] = stat
        stat.played += 1
        if report.relative:
            match outcomes[stat.scope, stat.owner_id]:
                case 0:
                    stat.wins += 1
                case 1:
                    stat.losses += 1
                case 2:
                    stat.draws += 1
                case 3:
                    stat.disconnects += 1
                case 4:
                    stat.desyncs += 1
        if policy and policy.counters:
            values = (
                report.values
                if stat.scope == "Game"
                else player_values[stat.owner_id]
                if stat.scope == "Player"
                else report.teams[stat.owner_id][1]
            )
            outcome = outcomes[stat.scope, stat.owner_id] if report.relative else None
            for counter in policy.counters:
                if counter.scope == stat.scope:
                    current[counter.field] = counter.calculate(current, values, outcome)
                    setattr(stat, counter.field, current[counter.field])
    if not rate or policy and not policy.elo:
        return
    key = (
        atlas_elo.placement_key(game, report.version)
        if rate and category == "Overall"
        else None
    )
    if policy:
        key = policy.placement
    settings = policy or atlas_rules.Policy(derive=category == "Ranked_2v2")
    factors = {
        cid: settings.factor(prior_games[owner]) for cid, owner in owners.items()
    }
    if key is not None:
        if report.relative and any(
            player.result in (3, 4) for player in report.players.values()
        ):
            return
        ratings = {cid: players[owner].rating for cid, owner in owners.items()}
        for cid, value in atlas_elo.placements(
            report, key, ratings, factors, settings.scale
        ).items():
            players[owners[cid]].rating = value
        return
    sides = _sides(report, settings.derive) if rate else None
    if policy and (
        not sides or (settings.team_size and len(sides[0]) != settings.team_size)
    ):
        raise ValueError("Invalid ranked roster")
    if not sides:
        return
    left, right = sides

    def mean(side: list[UUID]) -> float:
        return sum(players[owners[cid]].rating for cid in side) / len(side)

    expected = atlas_elo.expected(mean(left), mean(right), settings.scale)
    actual = (1, 0, 0.5)[report.players[left[0]].result]
    for side, sign in ((left, 1), (right, -1)):
        for cid in side:
            row = players[owners[cid]]
            rating = row.rating + atlas_elo.rounded(
                sign * factors[cid] * (actual - expected)
            )
            if not -(2**31) <= rating < 2**31:
                raise ValueError("Elo rating overflow")
            row.rating = rating


def _check_results(host: Report, peer: Report) -> None:
    # Roster order and personal keys may differ. Never apply contradictory
    # authoritative outcomes, or let a broken report override a completed one.
    if host.status == 2 or peer.status == 2:
        return
    if (
        host.version != peer.version
        or host.status != peer.status
        or host.relative != peer.relative
        or (peer.authoritative and host.players.keys() != peer.players.keys())
        or any(
            cid not in host.players or host.players[cid][:2] != p[:2]
            for cid, p in peer.players.items()
        )
        or any(
            tid not in host.teams or host.teams[tid][0] != result
            for tid, (result, _) in peer.teams.items()
        )
    ):
        raise ValueError("Conflicting session results")


def _legacy_report(snapshot: bytes, previous_id: UUID) -> Report:
    """Verify archived pre-SCJ1 rows before using them to corroborate scores."""
    from hashlib import md5

    digest = md5(
        snapshot[:8] + bytes(16) + snapshot[24:], usedforsecurity=False
    ).digest()
    if digest != snapshot[8:24]:
        raise ValueError("Invalid archived report checksum")
    return decode_snapshot(snapshot, previous_id)


def save_report(
    db: Session,
    match: AtlasSession,
    cid: UUID,
    profile: int,
    report: Report,
    digest: str,
    authoritative: bool | None,
) -> None:
    """Caller locks the parent session before admitting a player or report."""
    own = db.get(AtlasConnection, cid)
    if not own or own.session_id != match.id or own.profile_id != profile:
        raise ValueError("Invalid report intention")
    if (
        cid not in report.players
        or not 0 <= report.status <= 2
        or len(report.players) > 65535
    ):
        raise ValueError("Invalid roster")
    if report.relative and any(
        not 0 <= result <= 5
        for result in [
            *(p.result for p in report.players.values()),
            *(x[0] for x in report.teams.values()),
        ]
    ):
        raise ValueError("Invalid result")
    if report.teams and set(report.teams) != {p.team for p in report.players.values()}:
        raise ValueError("Invalid teams")
    payload = b"SCJ1" + bytes.fromhex(digest) + report_model.dump_json(report)

    if authoritative is not None and authoritative != report.authoritative:
        raise ValueError("Authority flag mismatch")
    if own.snapshot is not None:
        from hashlib import sha256

        if own.snapshot != payload and (
            own.snapshot.startswith(b"SCJ1")
            or sha256(own.snapshot).hexdigest() != digest
        ):
            raise ValueError("Conflicting resubmission")
        return
    owners = {
        row.id: row.profile_id
        for row in db.execute(
            select(AtlasConnection.id, AtlasConnection.profile_id).where(
                AtlasConnection.session_id == match.id,
                AtlasConnection.id.in_(report.players.keys()),
            )
        )
    }
    if len(owners) != len(report.players):
        raise ValueError("Player has not joined this session")
    is_host = cid == match.host_connection and profile == match.host_id
    if report.status < 2:
        # The session lock serializes this comparison with the first submit.
        # Only roster members may corroborate a host's result.
        compare = list(report.players) if is_host else [match.host_connection]
        previous = (
            select(AtlasConnection.id, AtlasConnection.snapshot)
            .where(
                AtlasConnection.session_id == match.id,
                AtlasConnection.id.in_(compare),
                AtlasConnection.snapshot.is_not(None),
            )
            .execution_options(yield_per=8)
        )
        for previous_id, snapshot in db.execute(previous):
            if snapshot is None:
                continue
            # Existing matches may contain pre-migration binary history.
            other = (
                report_model.validate_json(snapshot[36:])
                if snapshot.startswith(b"SCJ1")
                else _legacy_report(snapshot, previous_id)
            )
            if is_host:
                _check_results(report, other)
            else:
                _check_results(other, report)
    # Only the host is allowed to publish standings. Peer and broken reports
    # remain attached to their own connection and cannot score a second time.
    if is_host and report.authoritative and report.status < 2:
        title = db.scalar(select(Games.game_name).where(Games.game_id == match.game_id))
        ra3 = title == "redalert3pc" and report.version == 5
        rules = atlas_rules.load(match.game_id, title or "", report.version)
        if rules:
            active = {rule.category: rule for rule in rules if rule.enabled(report)}
            overall = active.pop("Overall", None)
            _record(
                db,
                match.game_id,
                report,
                owners,
                "Overall",
                overall is not None,
                overall,
            )
            for category, rule in active.items():
                _record(db, match.game_id, report, owners, category, True, rule)
        else:
            _record(db, match.game_id, report, owners, "Overall", not ra3)
        if ra3 and not rules:
            for key, size in ((74, 1), (75, 2)):
                if report.values.get(key) == 1:
                    if len(owners) != 2 * size or not _sides(report, size == 2):
                        raise ValueError("Invalid ranked roster")
                    _record(
                        db, match.game_id, report, owners, f"Ranked_{size}v{size}", True
                    )
    own.snapshot = payload
    own.submitted_at = datetime.now(UTC)
