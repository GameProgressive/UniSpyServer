from .results import RelayResult


class RelayResponse:
    @staticmethod
    def build(result: RelayResult) -> bytes:
        return result.payload
