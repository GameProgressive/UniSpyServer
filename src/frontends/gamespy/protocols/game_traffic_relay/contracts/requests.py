import core.contracts.game_traffic_relay.general as shared
from core.contracts.game_traffic_relay.general import (
    GtrHeartbeatData as GtrHeartbeatData,
)
from core.contracts.game_traffic_relay.general import InitPacketInfo as InitPacketInfo
from frontends.gamespy.protocols.game_traffic_relay.abstractions.contracts import (
    RequestBase,
)


class MessageRelayRequest(shared.MessageRelayRequest, RequestBase):
    pass
