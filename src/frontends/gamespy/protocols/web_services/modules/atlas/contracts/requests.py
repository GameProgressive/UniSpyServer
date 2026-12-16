"""Translate SDK StatisticsService SOAP requests and responses."""

from frontends.gamespy.library.network.http_data import HttpData
from frontends.gamespy.protocols.web_services.modules.atlas.abstractions.contracts import (
    RequestBase,
)


def parse_query(raw: HttpData) -> RequestBase:
    request = RequestBase.gs_parse(raw)
    params = request.request_dict.get("request", request.request_dict)
    if not isinstance(params, dict):
        request.request_dict = {}
        return request
    query = {
        key: params[key] for key in ("gameid", "version", "queryid") if key in params
    }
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
    request.request_dict = query
    return request
