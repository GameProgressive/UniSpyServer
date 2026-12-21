from core.contracts.gateway import Response

from .responses import LISTS

ACTIONS = set(LISTS) | {
    "BrigadeUpdate",
    "BrigadeDisband",
    "BrigadeByIDGet",
    "BrigadeMemberPerformAction",
    "RoleUpdate",
    "RoleRemove",
    "RoleEntitlementUpdate",
    "RoleEntitlementRemove",
    "BrigadeLogoUpdate",
    "BrigadeMessageSend",
    "BrigadeMemberMessageSend",
    "BrigadeMemberUpdate",
    "BrigadeMemberPromoteLeader",
    "BrigadeMemberEmailAndNickUpdate",
}


def exchange(name, request, call):
    if request.path == "/internal/brigades/matches":
        return call(request)
    if request.path != "/BrigadesService.svc":
        return Response(status=404)
    if request.method == "GET":
        return Response(
            headers={"Content-Type": "text/plain; charset=utf-8"},
            body=b"GameSpy Brigades endpoint",
        )
    if request.method != "POST":
        return Response(status=405)
    result = call(request)
    if result.status == 400:
        result.body = b"Malformed SOAP body or action"
    return result
