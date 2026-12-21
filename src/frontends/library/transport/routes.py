from core.contracts.routes import ROUTES, NAS_ACTIONS
from core.contracts.gateway import Request
from core.contracts.nintendo_wifi_connection.http import Request as ConsoleRequest
from frontends.nintendo_wifi_connection.library.form import decode_dwc_form


def route_for(listener: str, packet: Request | ConsoleRequest) -> str:
    """Select only allowlisted paths. Preserve protocol errors for unknown packets."""
    default = ROUTES[listener]
    action = None
    try:
        if listener == "NAS" and packet.method == "POST" and len(packet.body) <= 16384:
            if packet.path == "/pr":
                action = "FilterWords"
            elif packet.path == "/ac":
                fields = (
                    getattr(packet, "fields", None)
                    if hasattr(packet, "fields")
                    else decode_dwc_form(packet.body)
                )
                if fields is None:
                    return default
                action = NAS_ACTIONS.get(fields.get("action", "").strip().lower())
    except ValueError:
        return default
    if action is None:
        return default
    return default.rsplit("/", 1)[0] + "/" + action + "Handler"
