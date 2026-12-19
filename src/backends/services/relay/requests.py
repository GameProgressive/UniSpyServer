import backends.library.abstractions.contracts as lib
import core.contracts.relay as fnt
import core.contracts.relay_requests as fnt_relay


class RequestBase(lib.RequestBase):
    data: fnt.CreateRelay


class AllocateRequest(RequestBase):
    data: fnt.CreateRelay

    def check(self) -> None:
        for participant in self.data.participants:
            fnt.address(participant)


class LeaseRequest(lib.RequestBase):
    data: fnt_relay.LeaseCommand


class AuthorizeRequest(lib.RequestBase):
    data: fnt_relay.PathRequest
