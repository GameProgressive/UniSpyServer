from pydantic import Field, JsonValue

from core.contracts.gateway import GatewayResultBase


class BrigadesResult(GatewayResultBase):
    command_name: str = ""
    code: int = 0
    message: str = "Success"
    status_code: int = 0
    rows: list[dict[str, JsonValue]] = Field(default_factory=list, repr=False)


LISTS = {
    "BrigadeSearch": ("BrigadeList", "Brigade"),
    "BrigadesByProfileIDGet": ("BrigadeList", "Brigade"),
    "PlayerSearch": ("PlayerList", "BrigadeMember"),
    "BrigadeMemberListByStatusGet": ("BrigadeMemberList", "BrigadeMember"),
    "BrigadeMembersByBrigadeIDGet": ("BrigadeMemberList", "BrigadeMember"),
    "EntitlementListByGameIDGet": ("EntitlementList", "Entitlement"),
    "RoleListByBrigadeIDGet": ("RoleList", "Role"),
    "RoleEntitlementListGet": ("RoleEntitlementList", "RoleEntitlement"),
    "RoleEntitlementListByRoleIDGet": ("RoleEntitlementList", "RoleEntitlement"),
    "RoleEntitlementListByEntitlementIDGet": ("RoleEntitlementList", "RoleEntitlement"),
    "BrigadeMemberBrigadeListByStatusGet": (
        "BrigadeMemberWithBrigadeList",
        "BrigadeMemberWithBrigade",
    ),
    "BrigadeHistoryGet": ("HistoryList", "HistoryEntry"),
    "BrigadeMatchHistoryGet": ("HistoryList", "HistoryEntry"),
}
