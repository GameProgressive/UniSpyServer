"""PeerChat administrative overlays, scoped to the lifetime of this backend."""

from collections.abc import Sequence
from fnmatch import fnmatchcase
from itertools import count
from threading import RLock
from time import time

from backends.library.database.pg_orm import ChatUserCaches
from core.contracts.chat.enums import ChannelMemberMode, ChannelMemberRole, ChannelMode
from core.contracts.chat.modes import PolicyProperties


def matches(mask: str, value: str) -> bool:
    return fnmatchcase(value.casefold(), mask.casefold().replace("[", "[[]"))


class Policies:
    def __init__(self):
        self.lock = RLock()
        self.ids = count(1)
        self.records: dict[int, tuple[bool, PolicyProperties, float]] = {}

    def active(self, users: bool):
        now = time()
        with self.lock:
            for key, (_, _, expiry) in list(self.records.items()):
                if expiry and expiry <= now:
                    del self.records[key]
            return [item for kind, item, _ in self.records.values() if kind == users]

    def channel(self, room: str) -> PolicyProperties:
        props = PolicyProperties()
        for item in self.active(False):
            if matches(item.fields["chanmask"], room):
                props.fields.update(item.fields)
                if item.modes:
                    props.modes = item.modes
        return props

    def resolve(self, room: str, user: ChatUserCaches, profile: int | None):
        flags = set()
        host = f"{user.nick_name}!{user.user_name}@{user.remote_ip}"
        for record in self.active(True):
            item = record.fields
            if not matches(item["chanmask"], room):
                continue
            if item.get("profileid") and item["profileid"] != str(profile):
                continue
            if item.get("hostmask") and not matches(item["hostmask"], host):
                continue
            flags.update(record.modes)
        return flags

    def execute(
        self, cmd: str, args: list[str], nick: str, properties: PolicyProperties
    ) -> Sequence[str | tuple[str, PolicyProperties]]:
        fields = properties.fields
        users = "USERMODE" in cmd
        label = "LISTUSERMODE" if users else "LISTCHANPROPS"
        with self.lock:
            records = self.active(users)
            if cmd.startswith("LIST"):
                return [
                    (label, r)
                    for r in records
                    if matches(args[0], r.fields["chanmask"])
                    or matches(r.fields["chanmask"], args[0])
                ] + [(label, PolicyProperties(fields={"final": "1"}))]
            if cmd.startswith("DEL"):
                key = int(args[0]) if args[0].isdigit() else -1
                if key not in self.records or self.records[key][0] != users:
                    return [
                        "Failed to delete " + ("usermode" if users else "chanprops")
                    ]
                del self.records[key]
                return ["Usermode deleted"] if users else []
            if (not fields and not properties.modes) or len(records) >= 4096:
                return ["Invalid properties"]
            allowed = (
                {"hostmask", "profileid", "comment", "expiressec"}
                if users
                else {
                    "limit",
                    "password",
                    "topic",
                    "groupname",
                    "comment",
                    "entrymsg",
                    "expiresinsec",
                }
            )
            supported = (
                {
                    ChannelMemberMode.BANNED,
                    ChannelMemberMode.VOICE,
                    ChannelMemberMode.INVITED,
                    ChannelMemberRole.OPERATOR,
                    ChannelMemberRole.OWNER,
                }
                if users
                else set(ChannelMode)
            )
            if (users and not properties.modes) or any(
                mode not in supported for mode in properties.modes
            ):
                return ["Unsupported mode"]
            if fields.keys() - allowed:
                return ["Unsupported properties"]
            for field in ("limit", "expiressec", "expiresinsec", "profileid"):
                value = fields.get(field, "0")
                if (
                    not value.isascii()
                    or not value.isdigit()
                    or int(value) > 2147483647
                ):
                    return ["Invalid " + field]
            ttl = int(fields.get("expiressec", fields.get("expiresinsec", "0")))
            key = next(self.ids)
            record = PolicyProperties(
                fields={
                    "id": str(key),
                    "chanmask": args[0],
                    **fields,
                    "setByNick": nick,
                },
                modes=properties.modes,
            )
            self.records[key] = users, record, time() + ttl if ttl else 0
            if users:
                return [
                    ("SETUSERMODE", record),
                    ("SETUSERMODE", PolicyProperties(fields={"final": "1"})),
                ]
            return [
                (
                    "SETCHANPROPS",
                    PolicyProperties(fields={"id": str(key), "final": "1"}),
                )
            ]


policies = Policies()
