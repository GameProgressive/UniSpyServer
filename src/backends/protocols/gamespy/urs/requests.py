from core.contracts.urs import CreateRelay, address


class AllocateRequest(CreateRelay):
    def check(self) -> None:
        for participant in self.participants:
            address(participant)
