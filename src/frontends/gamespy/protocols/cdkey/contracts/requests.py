"""Parse GameSpy Keymaster UDP frames. An SDK integer can be signed on the wire."""

import re
import secrets
from collections import OrderedDict
from threading import Lock

from pydantic import Field

import core.contracts.cdkey.requests as fnt
from frontends.verification import local, operations

from ..abstractions.contracts import RequestBase
from ..abstractions.contracts import xcode as xcode
from ..aggregates.enums import CommandName
from ..aggregates.exceptions import PacketError

_challenges: OrderedDict[int, str] = OrderedDict()
_lock = Lock()


def check(response: str, challenge: str, reauth: bool) -> str:
    key_hash = operations.product_hash(response)
    key = local.credential("cdkey", key_hash) if key_hash else ""
    return (
        key_hash
        if key and operations.cdkey(key, key_hash, challenge, response, reauth)
        else ""
    )


def _number(value: str, *, signed: bool = True) -> int:
    if not re.fullmatch(r"-?[0-9]{1,10}", value):
        raise PacketError("invalid decimal")
    number = int(value)
    if not (-(1 << 31) if signed else 0) <= number <= 0xFFFFFFFF:
        raise PacketError("out of range")
    return number & 0xFFFFFFFF


class Auth(fnt.Auth, RequestBase):
    verified: bool = Field(exclude=True)

    @staticmethod
    def gs_parse(raw_request: object) -> "Auth":
        data = RequestBase.gs_parse(raw_request)
        if data.command_name not in (CommandName.AUTH,):
            raise PacketError("unexpected command")
        data_dict = data.model_dump()
        data_dict["product_id"] = _number(data.required("pid"), signed=False)
        data_dict["user_ip"] = _number(data.required("ip"))
        data_dict["session_key"] = _number(data.required("skey"))
        response = data.required("resp")
        challenge = data.required("ch")
        data_dict["key_hash"] = operations.product_hash(response)
        data_dict["verified"] = bool(check(response, challenge, False))
        ident = secrets.randbelow(0x7FFFFFFF) + 1 if data_dict["verified"] else 0
        value = secrets.token_hex(16) if ident else "0"
        data_dict.update(challenge_id=ident, next_challenge=value)
        if data_dict["verified"]:
            with _lock:
                _challenges[ident] = value
                if len(_challenges) > 4096:
                    _challenges.popitem(last=False)
        data = Auth(**data_dict)
        return data


class Disconnect(fnt.Disconnect, RequestBase):
    @staticmethod
    def gs_parse(raw_request: object) -> "Disconnect":
        data = RequestBase.gs_parse(raw_request)
        if data.command_name not in (CommandName.DISC,):
            raise PacketError("unexpected command")
        data_dict = data.model_dump()
        data_dict["product_id"] = _number(data.required("pid"), signed=False)
        digest = data.required("cd").lower()
        if not re.fullmatch("[a-f0-9]{32}", digest):
            raise PacketError("Invalid key identifier")
        data_dict["key_hash"] = digest
        data_dict["user_ip"] = _number(data.required("ip"))
        data = Disconnect(**data_dict)
        return data


class Reauth(fnt.Reauth, RequestBase):
    @staticmethod
    def gs_parse(raw_request: object) -> "Reauth":
        data = RequestBase.gs_parse(raw_request)
        if data.command_name not in ("uon", "un"):
            raise PacketError("unexpected command")
        data_dict = data.model_dump()
        data_dict["session_key"] = _number(data.required("skey"))
        proof = data.required("proof")
        with _lock:
            challenge = _challenges.get(data_dict["session_key"])
        data_dict["acknowledged"] = proof == "0" or challenge is None
        data_dict["verified_key"] = check(proof, challenge, True) if challenge else ""
        data = Reauth(**data_dict)
        return data


class Unavailable(fnt.Unavailable, RequestBase):
    @staticmethod
    def gs_parse(raw_request: object) -> "Unavailable":
        data = RequestBase.gs_parse(raw_request)
        if data.command_name not in (CommandName.UOFF,):
            raise PacketError("unexpected command")
        data_dict = data.model_dump()
        data_dict["session_key"] = _number(data.required("skey"))
        data = Unavailable(**data_dict)
        return data


class KeepAlive(fnt.KeepAlive, RequestBase):
    @staticmethod
    def gs_parse(raw_request: object) -> "KeepAlive":
        data = RequestBase.gs_parse(raw_request)
        if data.command_name not in (CommandName.KA,):
            raise PacketError("unexpected command")
        data_dict = data.model_dump()
        data = KeepAlive(**data_dict)
        return data


class PacketParser:
    """Dispatch a decoded frame without decoding its payload twice."""

    @staticmethod
    def gs_parse(raw_request: bytes) -> RequestBase:
        data = RequestBase.gs_parse(raw_request)
        match data.command_name:
            case CommandName.AUTH:
                return Auth.gs_parse(data)
            case CommandName.DISC:
                return Disconnect.gs_parse(data)
            case "uon" | "un":
                return Reauth.gs_parse(data)
            case CommandName.UOFF:
                return Unavailable.gs_parse(data)
            case CommandName.KA:
                return KeepAlive.gs_parse(data)
            case _:
                raise PacketError("unknown command")


# Existing SDK clients import this dispatcher by its original name.
PacketRequest = PacketParser
