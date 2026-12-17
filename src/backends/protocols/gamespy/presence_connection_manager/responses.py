from backends.library.abstractions.contracts import DataResponse
from core.contracts.presence_connection_manager.results import (
    BlockListResult,
    BuddyListResult,
    BuddyMessageFriendAddResult,
    GetProfileResult,
    LoginResult,
    NewUserResult,
    RegisterCDKeyResult,
    RegisterNickResult,
)
from core.contracts.presence_connection_manager.social import (
    BuddyEventsResult,
    SocialResult,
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


class SocialResponse(DataResponse):
    result: SocialResult


class NewUserResponse(DataResponse):
    result: NewUserResult


class BuddyEventsResponse(DataResponse):
    result: BuddyEventsResult
