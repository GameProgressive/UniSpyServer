from typing import cast

from frontends.gamespy.library.abstractions.connections import ServerParams
from frontends.gamespy.library.configs import CONFIG
from frontends.gamespy.protocols.presence_connection_manager.applications.client import (
    Client,
)
from frontends.gamespy.protocols.presence_connection_manager.applications.handlers import (
    BuddyMessageFriendAddHandler,
    LoginHandler,
    NewUserHandler,
)
from frontends.tests.gamespy.library.mock_objects import (
    ConnectionMock,
    LogMock,
    RequestHandlerMock,
    create_mock_url,
)


class ClientMock(Client):
    pass


def create_client() -> Client:
    CONFIG.unittest.is_raise_except = True
    handler = RequestHandlerMock()
    logger = LogMock()
    param = ServerParams(
        config=CONFIG.servers["PresenceConnectionManager"],
        client_cls=ClientMock,
        logger=logger,
    )
    conn = ConnectionMock(handler=handler, param=param)
    config = CONFIG.servers["PresenceConnectionManager"]
    create_mock_url(
        config, NewUserHandler, {"user_id": 0, "profile_id": 0, "operation_id": 0}
    )
    create_mock_url(
        config,
        LoginHandler,
        {
            "response_proof": "7f2c9c6685570ea18b7207d2cbd72452",
            "login_ticket": "0123456789012345678901__",
            "data": {
                "user_id": 0,
                "profile_id": 0,
                "nick": "test",
                "email": "test@gamespy.com",
                "unique_nick": "test_unique",
                "password_hash": "password",
                "email_verified_flag": True,
                "namespace_id": 0,
                "subprofile_id": 0,
                "banned_flag": False,
            },
            "subprofile_id": 1,
            "operation_id": 0,
            "user_data": "",
            "type": 0,
            "partner_id": 0,
            "user_challenge": "xMsHUXuWNXL3KMwmhoQZJrP0RVsArCYT",
        },
    )
    create_mock_url(
        config,
        BuddyMessageFriendAddHandler,
        {
            "operation_id": 0,
            "data": [
                {
                    "message": "hello",
                    "from_profile_id": 0,
                    "date": "20260807",
                    "signature": "",
                }
            ],
        },
    )
    return cast(Client, conn._client)
