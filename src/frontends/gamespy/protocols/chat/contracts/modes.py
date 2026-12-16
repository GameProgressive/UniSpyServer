"""Wire codes belong only to the GameSpy frontend."""

from core.contracts.chat.enums import (
    ChannelMemberMode,
    ChannelMemberRole,
    ChannelMode,
    ModeOperation,
)
from core.contracts.chat.modes import ModeChange, PolicyProperties

from ..aggregates.exceptions import MoreParametersException

CHANNEL = {
    "i": ChannelMode.INVITE_ONLY,
    "p": ChannelMode.PRIVATE,
    "s": ChannelMode.SECRET,
    "m": ChannelMode.MODERATED,
    "n": ChannelMode.NO_EXTERNAL_MESSAGES,
    "t": ChannelMode.OPERATOR_ONLY_TOPIC,
    "k": ChannelMode.PASSWORD_PROTECTED,
    "l": ChannelMode.USER_LIMIT,
    "e": ChannelMode.LIMIT_OPERATORS,
    "q": ChannelMode.QUIET,
}
MEMBER = {
    "o": ChannelMemberRole.OPERATOR,
    "v": ChannelMemberMode.VOICE,
    "b": ChannelMemberMode.BANNED,
}
POLICY_MEMBER = {**MEMBER, "O": ChannelMemberRole.OWNER, "I": ChannelMemberMode.INVITED}
CODES = {mode: code for code, mode in CHANNEL.items()}


def encode_channel(modes):
    return "+" + "".join(CODES[m] for m in modes) if modes else ""


def parse_changes(args: list[str]) -> list[ModeChange]:
    flags = args[0].replace("co", "o").replace("cv", "v")
    operation = None
    changes = []
    values = iter(args[1:])
    for flag in flags:
        if flag in "+-":
            operation = ModeOperation.ADD if flag == "+" else ModeOperation.REMOVE
            continue
        if not operation or flag not in CHANNEL | MEMBER:
            raise MoreParametersException("Invalid mode", "MODE")
        value = None
        if flag in MEMBER or (flag in "kl" and operation == ModeOperation.ADD):
            value = next(values, None)
            if not value:
                raise MoreParametersException("Missing mode argument", "MODE")
            if flag == "l":
                if (
                    not value.isascii()
                    or not value.isdigit()
                    or not 0 < int(value) <= 2147483647
                ):
                    raise MoreParametersException("Invalid limit", "MODE")
                value = int(value)
        changes.append(
            ModeChange(operation=operation, mode=(CHANNEL | MEMBER)[flag], value=value)
        )
    if not changes or (next(values, None) is not None and flags != "-k"):
        raise MoreParametersException("Invalid mode arguments", "MODE")
    return changes


def parse_properties(raw: str, users: bool) -> PolicyProperties:
    pairs = raw.strip().lstrip("\\").split("\\")
    if len(pairs) % 2 and not pairs[-1]:
        pairs.pop()
    if len(pairs) % 2:
        return PolicyProperties()
    fields = dict(zip(pairs[::2], pairs[1::2]))
    if "modeflags" in fields:
        fields["mode"] = fields.pop("modeflags")
    if "mode" in fields:
        mapping = POLICY_MEMBER if users else CHANNEL
        flags = fields["mode"].lstrip("+")
        if not flags or any(flag not in mapping for flag in flags):
            return PolicyProperties()
        fields.pop("mode")
        return PolicyProperties(fields=fields, modes=[mapping[flag] for flag in flags])
    return PolicyProperties(fields=fields)


def encode_properties(properties: PolicyProperties) -> str:
    reverse = {**CODES, **{v: k for k, v in POLICY_MEMBER.items()}}
    values = dict(properties.fields)
    if properties.modes:
        values["mode"] = "".join(reverse[m] for m in properties.modes)
    return "".join(f"\\{key}\\{value}" for key, value in values.items())


def member_prefix(role: ChannelMemberRole, modes: list[ChannelMemberMode]) -> str:
    if role in (ChannelMemberRole.OWNER, ChannelMemberRole.OPERATOR):
        return "@"
    if role == ChannelMemberRole.HALF_OPERATOR:
        return "%"
    return "+" if ChannelMemberMode.VOICE in modes else ""
