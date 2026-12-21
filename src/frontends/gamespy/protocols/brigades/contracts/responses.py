from xml.etree import ElementTree as ET

from core.contracts.gateway import Response
from frontends.library.transport.xml import render

from ..abstractions.contracts import ResponseBase
from . import results


class BrigadesResponse(ResponseBase):
    _result: results.BrigadesResult

    def __init__(self, result: results.BrigadesResult) -> None:
        assert isinstance(result, results.BrigadesResult)
        super().__init__(result)

    def build(self) -> None:
        if not self._result.command_name:
            self.sending_buffer = Response.model_validate(
                self._result, from_attributes=True
            )
            return
        self.sending_buffer = build_reply(self._result)


NAMESPACE = "http://gamespy.net/brigades/2008/08"


def build_reply(data: results.BrigadesResult) -> Response:
    action, status, code, message, rows = (
        data.command_name,
        data.status_code,
        data.code,
        data.message,
        data.rows,
    )

    def format_dates(values):
        from datetime import UTC, datetime

        return {
            key: datetime.fromtimestamp(value, UTC).isoformat(timespec="seconds")
            if key in ("DisbandDate", "CreatedDate", "DateAdded", "DateCreated")
            and isinstance(value, (float, int))
            else format_dates(value)
            if isinstance(value, dict)
            else value
            for key, value in values.items()
        }

    rows = [format_dates(row) for row in rows]

    def _add(node, tag, value):
        render(node, {tag: value})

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
        return build_reply(
            results.BrigadesResult(
                command_name=action, status_code=1, message="Backend error"
            )
        )
    return Response(body=xml, headers={"Content-Type": "text/xml; charset=utf-8"})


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
