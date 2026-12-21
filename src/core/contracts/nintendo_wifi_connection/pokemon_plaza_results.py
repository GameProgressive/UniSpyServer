from .http import NintendoHttpResultBase


class PokemonPlazaResult(NintendoHttpResultBase):
    """Backend result for pokemon plaza."""

    acknowledged: bool = False
    state_data: bytes | None = None
