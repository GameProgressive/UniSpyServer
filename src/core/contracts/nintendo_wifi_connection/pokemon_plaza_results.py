from .http import NintendoHttpResultBase


class PokemonPlazaResult(NintendoHttpResultBase):
    notice: str | None = None
    """Backend result for pokemon plaza."""

    acknowledged: bool = False
    state_data: bytes | None = None
