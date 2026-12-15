from fastapi import APIRouter

from backends.library.abstractions.rpc import protected_route, register_commands
from backends.protocols.sce.dme import handlers
from backends.urls import SCE_DME
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["SCE DME"],
    route_class=protected_route(
        rpc_token, max(ENDPOINTS[n].limit for n in ["DME", "DMEUDP", "DMENat"])
    ),
)


COMMANDS = (
    handlers.ConnectHandler,
    handlers.DisconnectHandler,
    handlers.KeepAliveHandler,
    handlers.EchoHandler,
    handlers.AdmitServerHandler,
    handlers.AdmitPlayerHandler,
    handlers.ReadyHandler,
    handlers.ReadyRequireHandler,
    handlers.ReadyTcpHandler,
    handlers.SetReceiveFlagHandler,
    handlers.BroadcastHandler,
    handlers.UnicastHandler,
    handlers.MulticastHandler,
    handlers.EndGameHandler,
    handlers.StartGameHandler,
    handlers.BeginGameSessionHandler,
    handlers.AddressProbeHandler,
    handlers.BindAddressHandler,
    handlers.EchoDatagramHandler,
    handlers.BroadcastDatagramHandler,
    handlers.UnicastDatagramHandler,
    handlers.MulticastDatagramHandler,
)
register_commands(router, SCE_DME, COMMANDS)
