"""Map public wire messages to a closed set of typed command RPCs."""

from core.contracts.ea import fesl_commands, theater_commands
from core.contracts.gateway import Request, Response
from core.contracts.listeners import ENDPOINTS
from core.contracts.routes import (
    EA_FESL,
    EA_THEATER,
    SCE_DME,
    SCE_MAS,
    SCE_MLS,
    SCE_MUIS,
    SCE_NP,
)
from core.contracts.sce import (
    dme_commands,
    mas_commands,
    mls_commands,
    muis_commands,
    np_commands,
)

SERVICES = {
    "mas": (SCE_MAS, mas_commands),
    "muis": (SCE_MUIS, muis_commands),
    "mls": (SCE_MLS, mls_commands),
    "dme": (SCE_DME, dme_commands),
    "np": (SCE_NP, np_commands),
    "fesl": (EA_FESL, fesl_commands),
    "theater": (EA_THEATER, theater_commands),
}


def invoke(name: str, packet: Request, command, send):
    prefix, api = SERVICES[ENDPOINTS[name].module]
    operation = api.identify(packet.method, packet.path, command)
    if operation is None:
        raise ValueError("Unknown command")
    if (ENDPOINTS[name].module in {"mas", "mls", "muis"} and command.tag == 11) or (
        ENDPOINTS[name].module == "dme" and command.tag not in (-1, 5)
    ):
        from frontends.sce.library.medius.application import decode

        command = decode(command, operation)
    from .registry import service_type

    return service_type(name).protocol_client.invoke(
        operation, name, packet, command, send, prefix
    )


from frontends.ea.library.frames import ea_command as ea_command


def dispatch(name: str, packet: Request, send, *, channels=None) -> Response:
    if ENDPOINTS[name].module in {"mas", "mls", "muis", "dme"}:
        from frontends.sce.library.medius.session import exchange

        return exchange(name, packet, send, channels)
    if name in {"NP", "NPUDP"}:
        from frontends.sce.protocols.np.contracts.wire import exchange as dispatch_np

        return dispatch_np(name, packet, send)
    from frontends.ea.library.frames import dispatch as exchange_ea

    return exchange_ea(name, packet, send)
