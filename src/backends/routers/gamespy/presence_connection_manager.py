from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF, OKResponse
from backends.protocols.gamespy.bfmc.notifications import listen as clan_listener
from backends.protocols.gamespy.presence_connection_manager import social
from backends.protocols.gamespy.presence_connection_manager.handlers import (
    AddBlockHandler,
    AddBuddyHandler,
    AuthAddBuddyHandler,
    BlockListRetriveHandler,
    BuddyListRetriveHandler,
    BuddyMessageFriendAddHandler,
    GetProfileHandler,
    KeepAliveHandler,
    LoginHandler,
    LogoutHandler,
    NewProfileHandler,
    NewUserHandler,
    RegisterCDKeyHandler,
    RegisterNickHandler,
    StatusHandler,
)
from backends.protocols.gamespy.presence_connection_manager.requests import (
    AddBlockRequest,
    AddBuddyRequest,
    AuthAddBuddyRequest,
    BlockListRetriveRequest,
    BuddyListRetriveRequest,
    BuddyMessageFriendAddRequest,
    GetProfileRequest,
    KeepAliveRequest,
    LoginRequest,
    LogoutRequest,
    NewProfileRequest,
    NewUserRequest,
    RegisterCDKeyRequest,
    RegisterNickRequest,
    StatusRequest,
)
from backends.protocols.gamespy.presence_connection_manager.responses import (
    BlockListRetriveResponse,
    BuddyListRetriveResponse,
    BuddyMessageFriendAddResponse,
    GetProfileResponse,
    LoginResponse,
    RegisterCDKeyResponse,
    RegisterNickResponse,
)
from backends.urls import PRESENCE_CONNECTION_MANAGER

router = APIRouter(tags=["Presence connection manager"])
router.websocket(f"{PRESENCE_CONNECTION_MANAGER}/clans")(clan_listener)


@router.post(f"{PRESENCE_CONNECTION_MANAGER}/LoginHandler", responses=RESPONSES_DEF)
def login(request: LoginRequest) -> LoginResponse:
    handler = LoginHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{PRESENCE_CONNECTION_MANAGER}/LogoutHandler", responses=RESPONSES_DEF)
def logout(request: LogoutRequest) -> OKResponse:
    handler = LogoutHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{PRESENCE_CONNECTION_MANAGER}/KeepAliveHandler", responses=RESPONSES_DEF)
def keep_alive(request: KeepAliveRequest) -> OKResponse:
    handler = KeepAliveHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{PRESENCE_CONNECTION_MANAGER}/NewUserHandler", responses=RESPONSES_DEF)
def new_user(request: NewUserRequest) -> OKResponse:
    handler = NewUserHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{PRESENCE_CONNECTION_MANAGER}/AddBlockHandler", responses=RESPONSES_DEF)
def add_block(request: AddBlockRequest) -> OKResponse:
    handler = AddBlockHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{PRESENCE_CONNECTION_MANAGER}/AddBuddyHandler", responses=RESPONSES_DEF)
def add_buddy(request: AddBuddyRequest) -> OKResponse:
    handler = AddBuddyHandler(request)
    handler.handle()
    return handler.response


@router.post(
    f"{PRESENCE_CONNECTION_MANAGER}/BuddyMessageFriendAddHandler",
    responses=RESPONSES_DEF,
)
def buddy_message_friend_add(
    request: BuddyMessageFriendAddRequest,
) -> BuddyMessageFriendAddResponse:
    handler = BuddyMessageFriendAddHandler(request)
    handler.handle()
    return handler.response


@router.post(
    f"{PRESENCE_CONNECTION_MANAGER}/AuthAddBuddyHandler", responses=RESPONSES_DEF
)
def auth_add_buddy_handler(request: AuthAddBuddyRequest) -> OKResponse:
    handler = AuthAddBuddyHandler(request)
    handler.handle()
    return OKResponse()


@router.post(
    f"{PRESENCE_CONNECTION_MANAGER}/GetProfileHandler", responses=RESPONSES_DEF
)
def get_profile(request: GetProfileRequest) -> GetProfileResponse:
    handler = GetProfileHandler(request)
    handler.handle()
    return handler.response


@router.post(
    f"{PRESENCE_CONNECTION_MANAGER}/NewProfileHandler", responses=RESPONSES_DEF
)
def new_proflie(request: NewProfileRequest) -> OKResponse:
    handler = NewProfileHandler(request)
    handler.handle()
    return handler.response


@router.post(
    f"{PRESENCE_CONNECTION_MANAGER}/RegisterCDKeyHandler", responses=RESPONSES_DEF
)
def register_cdkey(request: RegisterCDKeyRequest) -> RegisterCDKeyResponse:
    handler = RegisterCDKeyHandler(request)
    handler.handle()
    return handler.response


@router.post(
    f"{PRESENCE_CONNECTION_MANAGER}/RegisterNickHandler", responses=RESPONSES_DEF
)
def register_nick(request: RegisterNickRequest) -> RegisterNickResponse:
    handler = RegisterNickHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{PRESENCE_CONNECTION_MANAGER}/StatusHandler", responses=RESPONSES_DEF)
def status(request: StatusRequest) -> OKResponse:
    handler = StatusHandler(request)
    handler.handle()
    return handler.response


@router.post(
    f"{PRESENCE_CONNECTION_MANAGER}/BuddyListRetriveHandler", responses=RESPONSES_DEF
)
def buddy_list(request: BuddyListRetriveRequest) -> BuddyListRetriveResponse:
    handler = BuddyListRetriveHandler(request)
    handler.handle()
    return handler.response


@router.post(
    f"{PRESENCE_CONNECTION_MANAGER}/BlockListRetriveHandler", responses=RESPONSES_DEF
)
def block_list(request: BlockListRetriveRequest) -> BlockListRetriveResponse:
    handler = BlockListRetriveHandler(request)
    handler.handle()
    return handler.response


@router.post(
    f"{PRESENCE_CONNECTION_MANAGER}/UpdateProfileHandler", responses=RESPONSES_DEF
)
def updatepro(request: social.SocialRequest) -> social.SocialResponse:
    handler = social.UpdateProfileHandler(request)
    handler.handle()
    return handler.response


@router.post(
    f"{PRESENCE_CONNECTION_MANAGER}/UpdateUserInfoHandler", responses=RESPONSES_DEF
)
def updateui(request: social.SocialRequest) -> social.SocialResponse:
    handler = social.UpdateUserInfoHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{PRESENCE_CONNECTION_MANAGER}/DelBuddyHandler", responses=RESPONSES_DEF)
def delbuddy(request: social.SocialRequest) -> social.SocialResponse:
    handler = social.DelBuddyHandler(request)
    handler.handle()
    return handler.response


@router.post(
    f"{PRESENCE_CONNECTION_MANAGER}/BuddyMessageHandler", responses=RESPONSES_DEF
)
def bm(request: social.SocialRequest) -> social.SocialResponse:
    handler = social.BuddyMessageHandler(request)
    handler.handle()
    return handler.response


@router.post(
    f"{PRESENCE_CONNECTION_MANAGER}/StatusInfoHandler", responses=RESPONSES_DEF
)
def statusinfo(request: social.SocialRequest) -> social.SocialResponse:
    handler = social.StatusInfoHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{PRESENCE_CONNECTION_MANAGER}/InviteToHandler", responses=RESPONSES_DEF)
def inviteto(request: social.SocialRequest) -> social.SocialResponse:
    handler = social.InviteToHandler(request)
    handler.handle()
    return handler.response


@router.post(
    f"{PRESENCE_CONNECTION_MANAGER}/PlayerInviteHandler", responses=RESPONSES_DEF
)
def pinvite(request: social.SocialRequest) -> social.SocialResponse:
    handler = social.PlayerInviteHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{PRESENCE_CONNECTION_MANAGER}/QuietHandler", responses=RESPONSES_DEF)
def quiet(request: social.SocialRequest) -> social.SocialResponse:
    handler = social.QuietHandler(request)
    handler.handle()
    return handler.response


@router.post(f"{PRESENCE_CONNECTION_MANAGER}/RevokeHandler", responses=RESPONSES_DEF)
def revoke(request: social.SocialRequest) -> social.SocialResponse:
    handler = social.RevokeHandler(request)
    handler.handle()
    return handler.response


@router.post(
    f"{PRESENCE_CONNECTION_MANAGER}/DeleteProfileHandler", responses=RESPONSES_DEF
)
def delprofile(request: social.SocialRequest) -> social.SocialResponse:
    handler = social.DeleteProfileHandler(request)
    handler.handle()
    return handler.response


if __name__ == "__main__":
    import uvicorn
    from fastapi import FastAPI

    app = FastAPI()
    app.include_router(router)
    uvicorn.run(app, host="0.0.0.0", port=8080)
