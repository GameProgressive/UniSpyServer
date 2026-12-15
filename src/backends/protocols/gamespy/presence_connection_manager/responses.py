from backends.library.abstractions.contracts import DataResponse
from core.contracts.presence_connection_manager.results import (
    BlockListResult,
    BuddyListResult,
    BuddyMessageFriendAddResult,
    GetProfileResult,
    LoginResult,
    RegisterCDKeyResult,
    RegisterNickResult,
)


class LoginResponse(DataResponse):
    result: LoginResult


class BuddyListRetriveResponse(DataResponse):
    result: BuddyListResult


class BlockListRetriveResponse(DataResponse):
    result: BlockListResult


class GetProfileResponse(DataResponse):
    result: GetProfileResult


class BuddyMessageFriendAddResponse(DataResponse):
    result: BuddyMessageFriendAddResult


class RegisterCDKeyResponse(DataResponse):
    result: RegisterCDKeyResult


class RegisterNickResponse(DataResponse):
    result: RegisterNickResult
