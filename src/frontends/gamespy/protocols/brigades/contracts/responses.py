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


_OUTPUT_NAMES = {
    "game_id": "GameID",
    "brigade_id": "BrigadeID",
    "name": "Name",
    "tag": "Tag",
    "url": "Url",
    "creator_profile_id": "CreatorProfileID",
    "leader_profile_id": "LeaderProfileID",
    "recruiting_type": "RecruitingType",
    "motd": "MotD",
    "disbanded": "Disbanded",
    "disbanded_at": "DisbandDate",
    "created_at": "CreatedDate",
    "brigade_member_id": "BrigadeMemberID",
    "profile_id": "ProfileID",
    "added_at": "DateAdded",
    "status": "Status",
    "title": "Title",
    "role_id": "RoleID",
    "is_leader": "IsLeader",
    "entry_id": "HistoryEntryID",
    "actor_id": "InstigatingProfileID",
    "target_profile_id": "TargetProfileID",
    "access_level": "EntryType",
    "action": "Action",
    "notes": "Notes",
    "date_created": "DateCreated",
    "actor_name": "SourceProfileNickname",
    "target_name": "TargetProfileNickname",
    "reference_id": "ReferenceID",
    "role_name": "RoleName",
    "is_default": "IsDefault",
    "is_game_role": "IsGameRole",
    "entitlement_id": "EntitlementID",
    "role_entitlement_id": "RoleEntitlementID",
    "entitlement_name": "EntitlementName",
    "brigade_name": "BrigadeName",
}


def _soap_row(row):
    from datetime import UTC, datetime

    result = {}
    for name, value in row.items():
        if name == "added_at" and "brigade_member_id" in row:
            result["Description"] = ""
        if name == "is_leader":
            result["EmailOptIn"] = 0
        if name == "access_level" and row.get("reference_id"):
            value = "Match"
        if name == "disbanded_at" and value is None:
            value = ""
        if name in (
            "disbanded_at",
            "created_at",
            "added_at",
            "date_created",
        ) and isinstance(value, (float, int)):
            value = datetime.fromtimestamp(value, UTC).isoformat(timespec="seconds")
        result[_OUTPUT_NAMES[name]] = value
    if "disbanded" in row:
        result["Logos"] = {"Count": 0}
    return result


def build_reply(data: results.BrigadesResult) -> Response:
    action, rows = data.command_name, data.rows
    status, code, message = {
        "ok": (0, 0, "Success"),
        "backend_error": (1, 0, "Backend error"),
        "invalid_certificate": (3, 0, "Invalid certificate"),
        "logo_updates_are_not_supported": (1, 0, "Logo updates are not supported"),
        "malformed_request": (1, 0, "Malformed request"),
        "brigade_name_already_exists": (0, 4, "Brigade name already exists"),
        "brigade_tag_already_exists": (0, 5, "Brigade tag already exists"),
        "object_not_found": (0, 6, "Object not found"),
        "brigade_name_is_immutable": (0, 7, "Brigade name is immutable"),
        "game_id_is_immutable": (0, 8, "Game ID is immutable"),
        "brigade_is_invite_only": (0, 9, "Brigade is invite only"),
        "member_has_not_requested_to_join": (0, 10, "Member has not requested to join"),
        "brigade_member_not_found": (0, 11, "Brigade member not found"),
        "brigade_is_full": (0, 12, "Brigade is full"),
        "maximum_brigade_memberships_reached": (
            0,
            13,
            "Maximum brigade memberships reached",
        ),
        "requestor_is_not_in_the_same_brigade": (
            0,
            14,
            "Requestor is not in the same brigade",
        ),
        "brigade_member_has_already_been_removed": (
            0,
            15,
            "Brigade member has already been removed",
        ),
        "requestor_is_not_active_in_the_brigade": (
            0,
            16,
            "Requestor is not active in the brigade",
        ),
        "leader_cannot_be_removed": (0, 17, "Leader cannot be removed"),
        "entitlement_is_configured_on_the_role": (
            0,
            19,
            "Entitlement is configured on the role",
        ),
        "profile_is_not_brigade_leader": (0, 20, "Profile is not brigade leader"),
        "role_is_a_protected_game_role": (0, 21, "Role is a protected game role"),
        "no_permission_for_action": (0, 22, "No permission for action"),
        "action_is_not_valid": (0, 29, "Action is not valid"),
        "match_not_found": (0, 30, "Match not found"),
        "search_criteria_not_met": (0, 31, "Search criteria not met"),
        "unexpected_search_criteria": (0, 32, "Unexpected search criteria"),
        "wrong_search_criteria_data_type": (0, 33, "Wrong search criteria data type"),
    }[data.outcome]

    rows = [_soap_row(row) for row in rows]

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
            results.BrigadesResult(command_name=action, outcome="backend_error")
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
