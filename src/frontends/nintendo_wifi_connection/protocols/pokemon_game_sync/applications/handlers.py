from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class PokemonGameSyncHandler(CmdHandlerBase):
    _request: requests.PokemonGameSyncRequest
    _response: responses.PokemonGameSyncResponse
    _result: results.PokemonGameSyncResult

    def _data_operate(self):
        super()._data_operate()
        result = self._result
        if result.sync_outcome in ("unknown_player", "missing_id"):
            op = self._request.sync_action
            missing = result.sync_outcome == "missing_id"
            result.sync_outcome = (
                "unknown_player"
                if op in ("account.playstatus", "savedata.getbw")
                or (missing and op == "account.create.upload")
                else "missing"
            )
        if result.memory_link:
            if result.source_rom not in (
                20,
                21,
                22,
                23,
            ) or result.source_language not in (1, 2, 3, 4, 5, 7, 8):
                result.sync_outcome = "unavailable"
                result.body = b""
            elif result.source_rom in (22, 23):
                result.sync_outcome = "unsupported"
                result.body = b""
