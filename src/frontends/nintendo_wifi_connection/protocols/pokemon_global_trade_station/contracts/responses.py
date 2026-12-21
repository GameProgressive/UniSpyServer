from core.contracts.nintendo_wifi_connection.http import Response

from ..abstractions.contracts import ResponseBase
from . import results


class PokemonGTSResponse(ResponseBase):
    _result: results.PokemonGTSResult

    def __init__(self, result: results.PokemonGTSResult) -> None:
        assert isinstance(result, results.PokemonGTSResult)
        super().__init__(result)

    def build(self) -> None:
        from .records import trade

        r = self._result
        if r.notice is not None:
            from frontends.nintendo_wifi_connection.library.pokemon import format_notice

            format_notice(r)
        elif not r.headers and r.status == 200:
            r.headers["Content-Type"] = "application/octet-stream"
        if r.outcome is not None:
            code = {
                "ok": 1,
                "unavailable": 2,
                "missing": 5,
                "invalid": 12,
                "error": 14,
                "expired": 3,
                "pending": 4,
                "maintenance": 6,
                "crowded": 7,
                "room_count": 50,
                "already_listed": 5 if r.generation == 4 else 2,
                "no_exchange": 3 if r.generation == 4 else 5,
            }[r.outcome]
            r.body = code.to_bytes(2, "little")
        elif r.profile_special is not None:
            r.body = bytes(4) + (2 if r.profile_special else 0).to_bytes(4, "little")
        elif r.trade is not None:
            r.body = trade(*r.trade)
        elif r.battle is not None:
            generation, opponents, leaders = r.battle
            r.body = battle(228 if generation == 4 else 240, opponents, leaders)
        elif r.search_generation:
            r.body = (bytes([1, 0]) if r.search_generation == 5 else b"") + b"".join(
                r.offers
            )
        self.sending_buffer = Response.model_validate(
            self._result, from_attributes=True
        )


def battle(size, opponents, leaders):
    opponents.reverse()
    if opponents:
        # A partially populated room repeats the weakest opponents before
        # the ranked sequence. The final opponent is always the strongest.
        padding = [opponents[i % len(opponents)] for i in range(7 - len(opponents))]
        records = b"".join(padding + opponents)
    else:
        records = bytes(7 * size)
    return records + b"".join(leaders).ljust(30 * 34, bytes(1))
