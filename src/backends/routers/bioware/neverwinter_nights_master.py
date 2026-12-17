from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rest import limited_route
from backends.protocols.bioware.neverwinter_nights_master.handlers import (
    NWMasterHandler,
)
from backends.protocols.bioware.neverwinter_nights_master.requests import (
    NWMasterRequest,
)
from backends.protocols.bioware.neverwinter_nights_master.responses import (
    NWMasterResponse,
)
from backends.urls import BIOWARE_NWMASTER
from core.contracts.listeners import ENDPOINTS

router = APIRouter(
    tags=["BioWare NWMaster"],
    route_class=limited_route(max(ENDPOINTS[n].limit for n in ["NWMaster"])),
)


@router.post(f"{BIOWARE_NWMASTER}/DatagramHandler", responses=RESPONSES_DEF)
def process(request: NWMasterRequest) -> NWMasterResponse:
    handler = NWMasterHandler(request)
    handler.handle()
    return handler.response
