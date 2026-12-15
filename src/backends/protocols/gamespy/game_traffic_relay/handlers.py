import backends.protocols.gamespy.game_traffic_relay.data as data
from backends.library.abstractions.handler_base import HandlerBase
from backends.library.database.pg_orm import RelayServerCaches
from backends.protocols.gamespy.game_traffic_relay.requests import (
    GtrHeartBeatRequest,
)

from .responses import GtrHeartBeatResponse


class GtrHeartBeatHandler(HandlerBase):
    _request: GtrHeartBeatRequest
    response: GtrHeartBeatResponse

    def _data_operate(self) -> None:
        data.check_expired_server(self._session)
        info = data.search_relay_server(
            self._request.data.server_id,
            self._request.data.public_ip_address,
            self._session,
        )
        if info is None:
            info = RelayServerCaches(
                server_id=self._request.data.server_id,
                public_ip=self._request.data.public_ip_address,
                public_port=self._request.data.public_port,
                client_count=self._request.data.client_count,
            )
            data.create_relay_server(info, self._session)
        else:
            # refresh update time
            data.update_relay_server(info, self._session)
