from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.bioware.nwmaster.handlers import NWMasterHandler
from backends.protocols.bioware.nwmaster.requests import NWMasterRequest
from backends.protocols.bioware.nwmaster.responses import NWMasterResponse
from backends.urls import BIOWARE_NWMASTER
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["BioWare NWMaster"],
    route_class=protected_route(
        rpc_token, max(ENDPOINTS[n].limit for n in ["NWMaster"])
    ),
)


@router.post(f"{BIOWARE_NWMASTER}/DatagramHandler", responses=RESPONSES_DEF)
def process(request: NWMasterRequest) -> NWMasterResponse:
    handler = NWMasterHandler(request)
    handler.handle()
    return handler.response
