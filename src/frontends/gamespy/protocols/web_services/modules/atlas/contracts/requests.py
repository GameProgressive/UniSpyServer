"""Translate SDK StatisticsService SOAP requests and responses."""

import core.contracts.web_services.altas.statistics as fnt
from frontends.gamespy.library.network.http_data import HttpData

from ..abstractions.contracts import (
    RequestBase,
)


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
        data_dict["request_dict"] = _query(data.request_dict)
        data = StatisticsRequest(**data_dict)
        return data
