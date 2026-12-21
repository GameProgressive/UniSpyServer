"""Compatibility imports for the shared definitions."""

from core.contracts.presence_connection_manager.results import (
    AddBuddyResult as AddBuddyResult,
)
from core.contracts.presence_connection_manager.results import (
    BlockListResult as BlockListResult,
)
from core.contracts.presence_connection_manager.results import (
    BuddyListResult as BuddyListResult,
)
from core.contracts.presence_connection_manager.results import (
    BuddyMessageAuthResult as BuddyMessageAuthResult,
)
from core.contracts.presence_connection_manager.results import (
    BuddyMessageDataBase as BuddyMessageDataBase,
)
from core.contracts.presence_connection_manager.results import (
    BuddyMessageFriendAddResult as BuddyMessageFriendAddResult,
)
from core.contracts.presence_connection_manager.results import (
    BuddyMessageResult as BuddyMessageResult,
)
from core.contracts.presence_connection_manager.results import (
    BuddyMessageResultBase as BuddyMessageResultBase,
)
from core.contracts.presence_connection_manager.results import (
    BuddyMessageRevokResult as BuddyMessageRevokResult,
)
from core.contracts.presence_connection_manager.results import (
    BuddyMessageUTMResult as BuddyMessageUTMResult,
)
from core.contracts.presence_connection_manager.results import (
    GetProfileData as GetProfileData,
)
from core.contracts.presence_connection_manager.results import (
    GetProfileResult as GetProfileResult,
)
from core.contracts.presence_connection_manager.results import (
    KeepAliveResult as KeepAliveResult,
)
from core.contracts.presence_connection_manager.results import LoginData as LoginData
from core.contracts.presence_connection_manager.results import (
    LoginResult as SharedLoginResult,
)
from core.contracts.presence_connection_manager.results import (
    NewProfileResult as NewProfileResult,
)
from core.contracts.presence_connection_manager.results import (
    NewUserResult as NewUserResult,
)
from core.contracts.presence_connection_manager.results import (
    RegisterCDKeyResult as RegisterCDKeyResult,
)
from core.contracts.presence_connection_manager.results import (
    RegisterNickResult as RegisterNickResult,
)
from core.contracts.presence_connection_manager.results import (
    StatusInfoResult as StatusInfoResult,
)
from core.contracts.presence_connection_manager.results import (
    StatusResult as StatusResult,
)
from core.contracts.presence_connection_manager.social import BuddyEvent as BuddyEvent
from core.contracts.presence_connection_manager.social import (
    BuddyEventsResult as BuddyEventsResult,
)
from core.contracts.presence_connection_manager.social import (
    DeleteProfileResult as DeleteProfileResult,
)
from core.contracts.presence_connection_manager.social import (
    SocialNotificationResult as SocialNotificationResult,
)
from core.contracts.presence_connection_manager.social import (
    SocialResult as SocialResult,
)


class LoginResult(SharedLoginResult):
    remote_auth_ids: bool = False
