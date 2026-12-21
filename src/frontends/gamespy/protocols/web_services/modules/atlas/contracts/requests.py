"""Translate SDK StatisticsService SOAP requests and responses."""

import core.contracts.web_services.altas.statistics as fnt
from frontends.gamespy.library.network.http_data import HttpData

from ..abstractions.contracts import (
    RequestBase,
)


def _selection(
    scope: fnt.Scope, params: dict[str, str]
) -> tuple[list[int] | None, int, int]:
    if scope == "Game":
        if params:
            raise ValueError("Global game stats have no parameters")
        return [0], 0, 1
    key = "teamid" if scope == "Team" else "profileid"
    if set(params) == {key} or set(params) == {key + "s"}:
        raw = next(iter(params.values()))
        if len(raw) > 16384:
            raise ValueError("Owner list too long")
        ids = raw.split(",")
        if len(ids) > (1 if key in params else 1000):
            raise ValueError("Too many owners")
        owners = [int(value) for value in ids]
        if not all(0 <= value <= 4294967295 for value in owners):
            raise ValueError("Invalid owner")
        return owners, 0, len(owners)
    if params and params.keys() != {"pageindex", "pagesize"}:
        raise ValueError("Missing or unsupported page parameters")
    page, size = int(params.get("pageindex", "1")), int(params.get("pagesize", "100"))
    if not 1 <= page <= 4294967295 or not 1 <= size <= 1000:
        raise ValueError("Invalid page")
    return None, (page - 1) * size, size


def _query(fields: dict) -> dict:
    params = fields.get("request", fields)
    if not isinstance(params, dict):
        return {}
    query = {
        key: params[key]
        for key in ("gameid", "version", "queryid", "authcertificate", "authproof")
        if key in params
    }
    if "authcertificate" in query or "authproof" in query:
        from frontends.verification.certificate import authenticate

        query["certificate"] = query.pop("authcertificate", None)
        query["proof"] = query.pop("authproof", None)
        authenticate(query)
        query["certificate_present"] = True
    pairs = params.get("parameters")
    if pairs is not None:
        try:
            items = pairs["parameter"]
            if not isinstance(items, list):
                items = [items]
            values = {item["name"]: item["value"] for item in items}
            if len(values) != len(items):
                raise ValueError("Duplicate parameter")
            query["parameters"] = values
        except (KeyError, TypeError, ValueError):
            # Invalid requests still receive a typed statistics error.
            query = {}
    return query


class StatisticsRequest(fnt.StatisticsRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: HttpData) -> "StatisticsRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        query = _query(data.request_dict)
        try:
            owners, offset, size = _selection(
                fnt.SCOPES[data.command_name], query.pop("parameters", {})
            )
            query.update(owner_ids=owners, offset=offset, limit=size)
            if "queryid" in query and not query["queryid"]:
                data_dict["unknown_query"] = True
            else:
                data_dict.update(
                    query=fnt.StatsQuery.model_validate(query),
                    identity=query.get("identity"),
                    certificate_present=query.get("certificate_present", False),
                )
        except (ValueError, KeyError, TypeError, AttributeError):
            pass
        data_dict["request_dict"] = {}
        data = StatisticsRequest(**data_dict)
        return data
