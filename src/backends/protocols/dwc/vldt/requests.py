from core.contracts.dwc.http import Request
from core.contracts.dwc.pokemon import Record
from core.contracts.dwc.services import ServiceName, check_packet


class PokemonValidationRequest(Request):
    records: list[Record | None]

    def check(self) -> int:
        return check_packet(ServiceName.VLDT, self)
