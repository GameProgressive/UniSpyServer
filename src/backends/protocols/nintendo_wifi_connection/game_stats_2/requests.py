import backends.library.abstractions.contracts as lib
import core.contracts.nintendo_wifi_connection.game_stats_2_requests as fnt
import core.contracts.nintendo_wifi_connection.services as services

from ..limits import check_submission


class RequestBase(lib.RequestBase):
    data: fnt.GameStats2Request


class GameStats2Request(RequestBase):
    data: fnt.GameStats2Request

    def check(self) -> int:
        return check_submission(services.ServiceName.STATS, self.data)
