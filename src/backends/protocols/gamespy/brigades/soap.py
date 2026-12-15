"""GameSpy Brigades SOAP request fields and SDK result envelopes."""

from datetime import UTC, datetime
from xml.etree import ElementTree as ET

from core.contracts.gateway import Request, Response

NAMESPACE = "http://gamespy.net/brigades/2008/08"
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

_MESSAGES = {
    4: "Brigade name already exists",
    5: "Brigade tag already exists",
    6: "Object not found",
    7: "Brigade name is immutable",
    8: "Game ID is immutable",
    9: "Brigade is invite only",
    10: "Member has not requested to join",
    11: "Brigade member not found",
    12: "Brigade is full",
    13: "Maximum brigade memberships reached",
    14: "Requestor is not in the same brigade",
    15: "Brigade member has already been removed",
    16: "Requestor is not active in the brigade",
    17: "Leader cannot be removed",
    19: "Entitlement is configured on the role",
    20: "Profile is not brigade leader",
    21: "Role is a protected game role",
    22: "No permission for action",
    29: "Action is not valid",
    30: "Match not found",
    31: "Search criteria not met",
    32: "Unexpected search criteria",
    33: "Wrong search criteria data type",
}


class Rejected(Exception):
    def __init__(self, code: int):
        super().__init__(_MESSAGES[code])
        self.code = code


def parse(request: Request, soap_action: str) -> ET.Element:
    if len(request.body) > 512 * 1024:
        raise ValueError
    body = request.body.decode()
    if "<!DOCTYPE" in body or "<!ENTITY" in body or "\0" in body:
        raise ValueError
    root = ET.fromstring(body)
    for node in root.iter():
        node.tag = node.tag.rsplit("}", 1)[-1]
    if root.tag == "Envelope":
        root = child(root, "Body")
    if root.tag == "Body" and len(root) == 1:
        root = root[0]
    expected = soap_action.strip().strip('"').split("/")[-1]
    if root.tag not in ACTIONS or (expected and expected != root.tag):
        raise ValueError
    return root


def child(node: ET.Element, name: str) -> ET.Element:
    items = node.findall(name)
    if len(items) != 1:
        raise ValueError
    return items[0]


def string(
    node: ET.Element, key: str, default: str | None = None, maxlen: int = 2048
) -> str:
    if default is not None and node.find(key) is None:
        return default
    field = child(node, key)
    value = (field.text or "").strip()
    if len(field) or len(value) > maxlen or (not value and default is None):
        raise ValueError
    return value


def number(node: ET.Element, key: str, default: int | None = None) -> int:
    raw = string(node, key, str(default) if default is not None else None, 10)
    if not raw.isascii() or not raw.isdigit() or int(raw) > 0xFFFFFFFF:
        raise ValueError
    return int(raw)


def _add(node: ET.Element, tag: str, value: object):
    element = ET.SubElement(node, tag)
    if isinstance(value, dict):
        for key, item in value.items():
            _add(element, key, item)
    elif isinstance(value, bool):
        element.text = "true" if value else "false"
    elif isinstance(value, datetime):
        element.text = value.astimezone(UTC).isoformat(timespec="seconds")
    else:
        element.text = str(value)


def response(
    action: str,
    rows: list[dict] | None = None,
    *,
    status: int = 0,
    code: int = 0,
    message: str = "Success",
) -> Response:
    rows = rows or []
    env = ET.Element(
        "soap:Envelope", {"xmlns:soap": "http://schemas.xmlsoap.org/soap/envelope/"}
    )
    body = ET.SubElement(env, "soap:Body")
    wrapper = ET.SubElement(body, action + "Response", {"xmlns": NAMESPACE})
    result = ET.SubElement(wrapper, action + "Result")
    _add(result, "StatusCode", status)
    details = ET.SubElement(result, "Status")
    _add(details, "Count", int(bool(code)))
    if code:
        _add(details, "Code", code)
    _add(details, "Message", message)
    if status == 0:
        if action in LISTS:
            container, item = LISTS[action]
            target = ET.SubElement(result, container)
            _add(target, "Count", len(rows))
            for row in rows:
                _add(target, item, row)
        elif action == "BrigadeByIDGet" and rows:
            _add(result, "Brigade", rows[0])
        elif action in ("BrigadeUpdate", "RoleUpdate"):
            tag = "RoleID" if action == "RoleUpdate" else "BrigadeID"
            _add(result, tag, rows[0][tag] if rows else 0)
    xml = ET.tostring(
        env, encoding="utf-8", xml_declaration=True, short_empty_elements=False
    )
    if len(xml) > 4 * 1024**2:
        return response(action, status=1, message="Backend error")
    return Response(body=xml, headers={"Content-Type": "text/xml; charset=utf-8"})
