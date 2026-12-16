import core.contracts.bioware.nwmaster_requests as fnt

from ..abstractions.contracts import RequestBase


class NWMasterRequest(RequestBase):
    model = fnt.NWMasterRequest
