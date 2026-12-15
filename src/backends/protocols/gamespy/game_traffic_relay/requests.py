import backends.library.abstractions.contracts as lib
import core.contracts.game_traffic_relay.general as fnt


class RequestBase(lib.RequestBase):
    data: fnt.GtrHeartbeatData


class GtrHeartBeatRequest(RequestBase):
    data: fnt.GtrHeartbeatData
