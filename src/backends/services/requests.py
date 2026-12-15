from pydantic import model_validator

import backends.library.abstractions.contracts as lib
import core.contracts.services as fnt


class RequestBase(lib.RequestBase):
    data: fnt.Empty


class HealthRequest(RequestBase):
    data: fnt.Empty


class DiscoveryRequest(RequestBase):
    data: fnt.Discovery


class RegistrationRequest(RequestBase):
    data: fnt.Registration

    @model_validator(mode="after")
    def check_id(self):
        if self.info.server_id != self.data.config.server_id:
            raise ValueError("Inconsistent server ID")
        return self


class RemovalRequest(RequestBase):
    data: fnt.Removal

    @model_validator(mode="after")
    def check_id(self):
        if self.info.server_id != self.data.config.server_id:
            raise ValueError("Inconsistent server ID")
        return self
