"""One ephemeral queue per PeerChat room. Rejoining starts a new search."""

import re
import secrets
from collections import Counter, defaultdict
from ipaddress import IPv4Address

NICK = re.compile(r"[A-Za-z0-9_\-\[\]\\\x60^{}|]{1,63}")
RA3 = "redalert3pc"


class BadSearch(ValueError):
    pass


class Search:
    def __init__(self, game: str, nick: str, message: str, now: float):
        self.nick = nick
        self.started = now
        self.widened = False
        self.ra3 = game == RA3
        prefix, _, body = message.partition("\\CINFO\\")
        if (
            prefix
            or not body
            or len(body) > 4096
            or not body.isascii()
            or not body.isprintable()
        ):
            raise ValueError
        parts = body.removesuffix("\\").split("\\")
        fields = dict(zip(parts[::2], parts[1::2], strict=True))
        if len(fields) * 2 != len(parts):
            raise ValueError

        def number(key: str, signed: bool = False, bits: bool = False) -> int:
            value = fields.pop(key)
            if not re.fullmatch(
                r"[+-]?[0-9]+" if signed or bits else r"\+?[0-9]+", value
            ):
                raise ValueError
            result = int(value)
            if not -(1 << 31) <= result < (1 << 31 if signed else 1 << 32):
                raise ValueError
            # The SDK sometimes prints unsigned 32-bit words with %d.
            return result & 0xFFFFFFFF if bits else result

        maps = fields.pop("Maps", "")
        if not re.fullmatch(r"[01]{1,1024}", maps) or "1" not in maps:
            raise BadSearch("MBOT:BADMAPS")
        self.map_count = len(maps)
        self.maps = int(maps[::-1], 2)
        self.count = number("NumPlayers")
        self.ip = number("IP", bits=True)
        if (
            self.count not in {2, 4, 6, 8}
            or self.ip in {0, 0xFFFFFFFF}
            or IPv4Address(self.ip).is_multicast
        ):
            raise ValueError
        self.side = number("Side", True)
        self.color = number("Color", True)
        self.nat = number("NAT", True)
        ladder = number("LadID", True)
        exe = number("EXE", bits=True) if self.ra3 or "EXE" in fields else None
        ini = number("INI", bits=True) if self.ra3 or "INI" in fields else None
        self.widen = 0
        if self.ra3:
            # Only solo RA3 searches are supported. Broadcast preference is
            # accepted but the server always announces a non-broadcast match.
            self.points = number("Points", True)
            if (
                self.count != 2
                or ladder != 1
                or self.points < -1
                or number("Broadcast", True) not in {0, 1}
            ):
                raise ValueError
            self.rank = number("LadRank", True)
            self.point_range = number("PointRange")
            key = number("CMD", bits=True)
        else:
            pings = fields.pop("Pings", "")
            if not re.fullmatch(r"(?:[0-9A-Fa-f]{2}){1,256}", pings):
                raise BadSearch("MBOT:BADPINGS")
            self.pings = tuple(p * p for p in bytes.fromhex(pings))
            self.min_ping = min(self.pings)
            self.ping_limit = number("PingMax") ** 2 if "PingMax" in fields else 1000**2
            self.points = max(1, number("Points"))
            self.low = self.points * number("PointsMin")
            self.high = self.points * number("PointsMax")
            if self.low > self.high:
                raise ValueError
            self.widen = number("Widen")
            self.discons = number("Discons")
            self.discon_limit = number("DisconMax")
            key = number("LadPass", bits=True)
        self.pool = ladder, key, self.count, exe, ini
        if fields:
            raise ValueError

    def accepts(self, other: "Search") -> bool:
        return self.widened or (
            self.low <= other.points * 100 <= self.high
            and (not self.discon_limit or other.discons <= self.discon_limit)
        )

    def compatible(self, other: "Search") -> bool:
        if self.pool != other.pool or self.map_count != other.map_count:
            return False
        if self.ra3:
            if -1 in {self.points, other.points}:
                return self.points == other.points or self.widened and other.widened
            diff = abs(self.points - other.points)
            return (self.widened or diff <= self.point_range) and (
                other.widened or diff <= other.point_range
            )
        if (
            len(self.pings) != len(other.pings)
            or not self.accepts(other)
            or not other.accepts(self)
        ):
            return False
        limit = min(2**32 if s.widened else s.ping_limit for s in (self, other))
        if self.min_ping + other.min_ping > limit:
            return False
        return limit >= 2 * 255**2 or any(
            a + b <= limit for a, b in zip(self.pings, other.pings)
        )

    def describe(self) -> str:
        common = f"{self.nick} {self.ip} {self.side} {self.color} {self.nat}"
        return f"{common} {self.points} {self.rank} -1" if self.ra3 else common


class Matchmaker:
    def __init__(self, game: str):
        self.game = game
        self.members: dict[str, str] = {}
        self.queue: dict[str, Search] = {}
        self.matched: set[str] = set()
        self._changed = False

    def join(self, nick: str):
        if not NICK.fullmatch(nick) or nick.lower() in self.members:
            return
        if len(self.members) >= 1024:
            raise ConnectionError("MatchBot room at capacity")
        self.members[nick.lower()] = nick

    def leave(self, nick: str):
        key = nick.lower()
        self.members.pop(key, None)
        if self.queue.pop(key, None) is not None:
            self._changed = True
        self.matched.discard(key)

    def message(self, nick: str, message: str, now: float) -> str | None:
        key = nick.lower()
        if key not in self.members:
            return None
        if message == "\\WIDEN":
            if key not in self.queue:
                return "MBOT:CANTSENDWIDENNOW"
            if not self.queue[key].widened:
                self.queue[key].widened = True
                self._changed = True
            return "MBOT:WIDENINGSEARCH"
        if not message.startswith("\\CINFO"):
            return None
        if key in self.matched or key in self.queue:
            return "MBOT:CANTSENDCINFONOW"
        try:
            search = Search(self.game, self.members[key], message, now)
        except BadSearch as exc:
            return str(exc)
        except (ValueError, KeyError):
            return "MBOT:BADCINFO"
        self.queue[key] = search
        self._changed = True
        count = sum(item.pool == search.pool for item in self.queue.values())
        return f"MBOT:WORKING {count}"

    def pool_sizes(self) -> list[tuple[str, str]]:
        counts = Counter(item.pool for item in self.queue.values())
        return [
            (item.nick, f"MBOT:POOLSIZE {counts[item.pool]}")
            for item in self.queue.values()
        ]

    def matches(self, now: float) -> list[tuple[str, str]]:
        for search in self.queue.values():
            if (
                not search.widened
                and search.widen
                and now - search.started >= search.widen
            ):
                search.widened = True
                self._changed = True
        if not self._changed:
            return []
        # Only compare compatible builds and map-vector lengths, preserving FIFO
        # order even when different pools finish on the same tick.
        waiting = sorted(self.queue.values(), key=lambda s: (s.started, s.nick.lower()))
        pools = defaultdict(list)
        for search in waiting:
            pools[search.pool, search.map_count].append(search)
        replies = []
        for first in waiting:
            if first.nick.lower() in self.matched:
                continue
            group = [first]
            maps = first.maps
            candidates = pools[first.pool, first.map_count]
            if len(candidates) < first.count:
                continue
            for other in candidates:
                if (
                    other is first
                    or other.nick.lower() in self.matched
                    or not maps & other.maps
                    or not all(s.compatible(other) for s in group)
                ):
                    continue
                maps &= other.maps
                group.append(other)
                if len(group) == first.count:
                    break
            if len(group) < first.count:
                continue
            chosen = secrets.choice(
                [i for i in range(first.map_count) if maps & 1 << i]
            )
            header = f"MBOT:MATCHED {chosen} {secrets.randbelow(2**31 - 1)}"
            if first.ra3:
                header += " 0"
            message = " ".join([header, *(s.describe() for s in group)])
            for participant in group:
                nick = participant.nick
                del self.queue[nick.lower()]
                self.matched.add(nick.lower())
                replies.append((nick, message))
        self._changed = bool(replies and self.queue)
        return replies
