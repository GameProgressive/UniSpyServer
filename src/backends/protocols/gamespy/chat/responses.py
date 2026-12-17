from backends.library.abstractions.contracts import DataResponse
from core.contracts.chat.results import (
    AtmResult,
    ControlResult,
    CryptResult,
    GetChannelKeyResult,
    GetCKeyResult,
    GetKeyResult,
    JoinResult,
    KickResult,
    ListResult,
    LoginResult,
    ModeResult,
    NamesResult,
    NickResult,
    NoticeResult,
    PartResult,
    PingResult,
    PrivateResult,
    SetChannelKeyResult,
    SetCKeyResult,
    TopicResult,
    UtmResult,
    WhoIsResult,
    WhoResult,
)


class PingResponse(DataResponse):
    result: PingResult


class CryptResponse(DataResponse):
    result: CryptResult


class GetKeyResponse(DataResponse):
    result: GetKeyResult


class ListResponse(DataResponse):
    result: ListResult


class NickResponse(DataResponse):
    result: NickResult


class LoginResponse(DataResponse):
    result: LoginResult


class WhoResponse(DataResponse):
    result: WhoResult


class WhoIsResponse(DataResponse):
    result: WhoIsResult


class JoinResponse(DataResponse):
    result: JoinResult


class GetChannelKeyResponse(DataResponse):
    result: GetChannelKeyResult


class GetCKeyResponse(DataResponse):
    result: GetCKeyResult


class KickResponse(DataResponse):
    result: KickResult


class ModeResponse(DataResponse):
    result: ModeResult


class NamesResponse(DataResponse):
    result: NamesResult


class PartResponse(DataResponse):
    result: PartResult


class SetChannelKeyResponse(DataResponse):
    result: SetChannelKeyResult


class SetCKeyResponse(DataResponse):
    result: SetCKeyResult


class TopicResponse(DataResponse):
    result: TopicResult


class AtmResponse(DataResponse):
    result: AtmResult


class UtmResponse(DataResponse):
    result: UtmResult


class NoticeResponse(DataResponse):
    result: NoticeResult


class PrivateResponse(DataResponse):
    result: PrivateResult


from backends.library.abstractions.contracts import DataResponse
from core.contracts.chat.results import RelayResult


class RelayResponse(DataResponse):
    result: RelayResult


class ControlResponse(DataResponse):
    result: ControlResult


# Compatibility aliases for existing Python imports.
NicksResponse = NickResponse
GetCkeyResponse = GetCKeyResponse
