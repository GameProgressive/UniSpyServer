from core.contracts.nintendo_wifi_connection.http import Response

from ..abstractions.contracts import ResponseBase
from . import results


class PokemonGameSyncResponse(ResponseBase):
    _result: results.PokemonGameSyncResult

    def __init__(self, result: results.PokemonGameSyncResult) -> None:
        assert isinstance(result, results.PokemonGameSyncResult)
        super().__init__(result)

    def build(self) -> None:
        import struct

        r = self._result
        if r.bitlist:
            try:
                if r.default_bits is not None:
                    r.body = bytes.fromhex(r.default_bits)
                if len(r.body) != 128:
                    raise ValueError
            except ValueError:
                self.sending_buffer = Response(status=503)
                return
        if r.sync_code is not None:
            r.headers["Content-Type"] = "text/plain"
            r.body = struct.pack("<I124x", r.sync_code) + (
                struct.pack("<H", r.player_status)
                if r.player_status is not None
                else r.body
            )
        self.sending_buffer = Response.model_validate(
            self._result, from_attributes=True
        )
