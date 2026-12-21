"""Compatibility imports for the shared definitions."""

from core.contracts.server_browser.v2.results import ClientMessage as ClientMessage
from core.contracts.server_browser.v2.results import (
    P2PGroupRoomListResult as P2PGroupRoomListResult,
)
from core.contracts.server_browser.v2.results import PushKeysResult as PushKeysResult
from core.contracts.server_browser.v2.results import (
    ServerFullInfoListResult as ServerFullInfoListResult,
)
from core.contracts.server_browser.v2.results import (
    ServerInfoResult as ServerInfoResult,
)
from core.contracts.server_browser.v2.results import (
    ServerMainListResult as ServerMainListResult,
)

from ..aggregates.enums import DataKeyType

# Default SDK field order used by both the field declaration and delta encoder.
PUSH_KEYS = (
    ("country", DataKeyType.STRING),
    ("gamemode", DataKeyType.STRING),
    ("gametype", DataKeyType.STRING),
    ("gamever", DataKeyType.STRING),
    ("hostname", DataKeyType.STRING),
    ("mapname", DataKeyType.STRING),
    ("maxplayers", DataKeyType.BYTE),
    ("numplayers", DataKeyType.BYTE),
    ("password", DataKeyType.BYTE),
)
