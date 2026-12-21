import hashlib
import hmac

from pydantic import Field

import core.contracts.game_status.requests as fnt
from frontends.gamespy.library.title_keys import TITLE_KEYS

from ..abstractions.contracts import RequestBase
from ..aggregates.enums import (
    AuthMethod,
)
from ..aggregates.exceptions import GSException


def game_proof(challenge: str, secret: str) -> str:
    value = 0
    for byte in challenge.encode("ascii"):
        value = (value * -1664117991 + byte) & 0xFFFFFFFF
    if value >= 2**31:
        value -= 2**32
    return hashlib.md5(f"{value}{secret}".encode()).hexdigest()


class AuthGameRequest(fnt.AuthGameRequest, RequestBase):
    response: str | None = None

    def verify_challenge(self, challenge: str) -> None:
        secret = TITLE_KEYS.get(self.game_name.lower())
        if not (
            secret
            and self.response
            and self.response.isascii()
            and len(challenge) == 20
            and challenge.isascii()
            and challenge.isdecimal()
            and hmac.compare_digest(
                game_proof(challenge, secret), self.response.lower()
            )
        ):
            raise GSException("Invalid game authentication")
        self.response = None
        self.request_dict.pop("response", None)

    @staticmethod
    def gs_parse(raw_request: str) -> "AuthGameRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict.update(port=None)
        data_dict["game_name"] = data.request_dict["gamename"]
        data_dict["response"] = data.request_dict.get("response")
        data_dict["port"] = data.request_dict.get("port")
        data = AuthGameRequest(**data_dict)
        return data


class AuthPlayerRequest(fnt.AuthPlayerRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "AuthPlayerRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict.update(
            profile_id=None,
            auth_token=None,
            cdkey_hash=None,
            nick=None,
        )
        if "pid" in data.request_dict and "resp" in data.request_dict:
            data_dict["profile_id"] = data.request_dict["pid"]
            data_dict["response"] = data.request_dict["resp"]
            data_dict["auth_type"] = AuthMethod.PROFILE_ID_AUTH

        elif "authtoken" in data.request_dict and "response" in data.request_dict:
            data_dict["auth_token"] = data.request_dict["authtoken"]
            data_dict["response"] = data.request_dict["response"]
            data_dict["auth_type"] = AuthMethod.PARTNER_ID_AUTH

        elif "keyhash" in data.request_dict and "nick" in data.request_dict:
            data_dict["cdkey_hash"] = data.request_dict["keyhash"]
            data_dict["nick"] = data.request_dict["nick"]
            data_dict["response"] = data.request_dict["keyhash"]
            data_dict["auth_type"] = AuthMethod.CDKEY_AUTH
        else:
            raise GSException("unknown authp request type")
        data = AuthPlayerRequest(**data_dict)
        return data


class GetPlayerDataRequest(fnt.GetPlayerDataRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "GetPlayerDataRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()

        data_dict["profile_id"] = data.request_dict["pid"]
        data_dict["storage_type"] = data.request_dict["ptype"]
        data_dict["data_index"] = data.request_dict["dindex"]
        key_str = data.request_dict.get("keys")
        data_dict.update(keys=[])
        if not key_str:
            data_dict["is_get_all_data"] = True
        else:
            data_dict["keys"] = key_str.split("\x01")
            data_dict["is_get_all_data"] = False
        data = GetPlayerDataRequest(**data_dict)
        return data


class GetProfileIdRequest(fnt.GetProfileIdRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: str) -> "GetProfileIdRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["nick"] = data.request_dict["nick"]
        data_dict["key_hash"] = data.request_dict["keyhash"]
        data = GetProfileIdRequest(**data_dict)
        return data


class NewGameRequest(fnt.NewGameRequest, RequestBase):
    challenge: str | None = Field(default=None, exclude=True)

    @staticmethod
    def gs_parse(raw_request: str) -> "NewGameRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict.update(is_client_local_storage_available=True)
        data_dict["session_key"] = data.request_dict.get("sesskey")
        data_dict["challenge"] = data.request_dict.get("challenge")
        data_dict["connection_id"] = int(data.request_dict.get("connid", 0))
        if data_dict["session_key"] is None and data_dict["challenge"] is None:
            raise GSException("Authentication info missing")
        data = NewGameRequest(**data_dict)
        return data


class SetPlayerDataRequest(fnt.SetPlayerDataRequest, RequestBase):
    __doc__ = fnt.SetPlayerDataRequest.__doc__

    @staticmethod
    def gs_parse(raw_request: str) -> "SetPlayerDataRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        data_dict["is_key_value"] = data.request_dict["kv"]
        data_dict["profile_id"] = data.request_dict["pid"]
        data_dict["storage_type"] = data.request_dict["ptype"]
        data_dict["data_index"] = data.request_dict["dindex"]
        data_dict["length"] = int(data.request_dict["length"])
        data_dict["game_data"] = data.request_dict["data"]
        data = SetPlayerDataRequest(**data_dict)
        return data


class UpdateGameRequest(fnt.UpdateGameRequest, RequestBase):
    fields: dict[str, str] | None = Field(default=None, exclude=True)

    @staticmethod
    def gs_parse(raw_request: str) -> "UpdateGameRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        from . import snapshot

        data_dict["game_data"] = data.request_dict["gamedata"]
        try:
            data_dict["fields"] = snapshot.fields_for(data_dict["game_data"])
        except ValueError:
            data_dict["fields"] = None
        data_dict["is_done"] = data.request_dict["done"]
        data_dict["session_key"] = data.request_dict["sesskey"]
        data_dict["connection_id"] = data.request_dict.get("connid")
        data_dict["is_local_storage"] = data.request_dict.get("dl", "0")
        data = UpdateGameRequest(**data_dict)
        if data.fields and data.connection_id:
            data.verify_players()
        if data.fields:
            from .match import normalize

            try:
                data.match = normalize(data.fields)
            except ValueError:
                data.match = None
        return data

    def verify_players(self, challenge: str | None = None) -> None:
        from frontends.verification import local, operations

        fields = self.fields or {}
        auth = {k: v for k, v in fields.items() if k.startswith("auth_")}
        self.fields = {
            k: v for k, v in fields.items() if not k.startswith(("id_", "auth_"))
        }
        self.request_dict.clear()
        checks = []
        candidates = {}
        for key, pid in self.fields.items():
            if not key.startswith("pid_") or pid == "0":
                continue
            secret = local.credential("gamestats", pid)
            checks.append((secret, auth.get("auth_" + key[4:], "")))
            candidates[pid] = secret
        try:
            connection = self.connection_id or 0
            if operations.statistics(connection, self.session_key, challenge, checks):
                self.candidates = candidates
        except ValueError:
            self.candidates = {}
