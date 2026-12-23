import math
import re
from xml.etree import ElementTree as ET

from pydantic import BaseModel

import core.contracts.gamespy.direct2game_requests as fnt
from core.contracts.gateway import Request
from frontends.library.transport.soap import object_field as child
from frontends.library.transport.soap import repeated, uint
from frontends.library.transport.soap import scalar as field
from frontends.library.transport.xml import capture_packet, credentials, operation
from frontends.verification.certificate import authenticate

from ..abstractions.contracts import RequestBase


def parse_cents(value: str) -> int:
    if not value:
        return 0
    if not re.fullmatch(r"-?[0-9]+(?:\.[0-9]*)?", value):
        raise ValueError("Invalid monetary amount")
    whole, _, fraction = value.removeprefix("-").partition(".")
    amount = int(whole) * 100 + int((fraction + "00")[:2])
    cents = -amount if value.startswith("-") else amount
    if not fnt.MIN_CENTS <= cents <= fnt.MAX_CENTS:
        raise ValueError("Monetary amount out of range")
    return cents


class Direct2GameRequest(fnt.Direct2GameRequest, RequestBase):
    @staticmethod
    def gs_parse(raw_request: dict | BaseModel) -> "Direct2GameRequest":
        data = RequestBase.gs_parse(raw_request)
        data_dict = data.model_dump()
        command = fnt.Direct2GameCommand()
        if not data_dict["path"].startswith("/internal/"):
            packet = Request.model_validate(
                {key: value for key, value in data_dict.items() if key in Request.model_fields}
            )
            snapshot = capture_packet(packet)
            if data_dict["method"] == "POST":
                try:
                    decoded = operation(
                        packet.body,
                        strict=True,
                    )
                except (ET.ParseError, ValueError):
                    command = fnt.Direct2GameCommand(malformed=True)
                else:
                    if snapshot is not None:
                        snapshot.command_name = decoded.command_name
                        snapshot.request_dict = decoded.model_copy(deep=True).request_dict
                    try:
                        values = credentials(
                            decoded, "request", "certificate", "proof", "gameid"
                        )
                        authenticate(values)
                        fields = values["request_dict"]
                        if decoded.command_name in ("GetOrderTotal", "PlaceOrder"):
                            values["root_order_id"], values["order"] = order_input(
                                fields
                            )
                            fields.pop("order")
                        elif decoded.command_name == "GetDownloadInfo":
                            values["file_id"] = uint(fields, "fileid")
                        elif decoded.command_name == "GetItemActivationData":
                            values["package_id"] = uint(fields, "packageid")
                        elif decoded.command_name == "GetUserCreditCards":
                            values["valid_only"] = flag(fields, "returnvalidonly")
                        elif decoded.command_name == "CheckForContentUpdates":
                            values["required_only"] = flag(fields, "requiredonly")
                            values["downloads"] = [
                                (item, url, version)
                                for (item, url), version in installed(fields).items()
                            ]
                            fields.pop("downloadeditems", None)
                        if decoded.command_name in (
                            "GetStoreAvailability",
                            "GetStoreExtensionData",
                            "GetItemDetails",
                            "GetItemsByCategory",
                            "GetAllItems",
                        ):
                            values.update(
                                version=uint(fields, "version"),
                                region=field(fields, "region", ""),
                                access_token=field(fields, "accesstoken", ""),
                            )
                            if decoded.command_name == "GetItemDetails":
                                values["item_id"] = uint(fields, "itemid")
                            elif decoded.command_name == "GetItemsByCategory":
                                values["category"] = field(
                                    child(fields, "category"), "name"
                                )
                        elif decoded.command_name == "GetPurchaseHistory":
                            values["access_token"] = field(fields, "accesstoken", "")
                        elif decoded.command_name == "GetPlacedOrder":
                            values["root_order_id"] = field(fields, "rootorderid")
                        values.pop("request_dict")
                        command = fnt.Direct2GameCommand(**values)
                    except ValueError:
                        command = fnt.Direct2GameCommand(
                            command_name=decoded.command_name, malformed=True
                        )
            from .wire import ENDPOINTS

            header = (
                data_dict.get("headers", {})
                .get("soapaction", "")
                .strip()
                .strip('"')
                .rsplit("/", 1)[-1]
            )
            if command.command_name not in ENDPOINTS.get(data_dict["path"], set()) or (
                header and header != command.command_name
            ):
                command = fnt.Direct2GameCommand(malformed=True)
            if snapshot is not None:
                data_dict["debug_request"] = snapshot
            for key in ("headers", "query", "body"):
                data_dict.pop(key, None)
        data_dict.update(dict(command))
        data = Direct2GameRequest(**data_dict)
        return data


def flag(parent: dict, name: str) -> bool:
    value = field(parent, name, "0").lower()
    if value not in ("true", "false", "1", "0"):
        raise ValueError("Invalid flag")
    return value in ("true", "1")


def installed(request: dict) -> dict[tuple[int, int], float]:
    versions = {}
    for item in (
        repeated(child(request, "downloadeditems"), "download")
        if "downloadeditems" in request
        else []
    ):
        version = float(field(item, "version"))
        if not math.isfinite(version) or abs(version) > 3.4028235e38:
            raise ValueError("Invalid download version")
        versions[uint(item, "itemid"), uint(item, "downloadurlid")] = version
    return versions


def order_input(request: dict) -> tuple[str, dict]:
    order = child(request, "order")
    lines = repeated(child(order, "orderitems"), "orderitem")
    items = []
    ids = set()
    if not 1 <= len(lines) <= 256:
        raise ValueError("Invalid order size")
    for line in lines:
        item_id = uint(line, "itemid")
        quantity = uint(line, "quantity")
        if not quantity or item_id in ids:
            raise ValueError("Duplicate item or zero quantity")
        ids.add(item_id)
        items.append(
            {
                "itemid": item_id,
                "externalid": field(line, "externalid", ""),
                "name": field(line, "name", ""),
                "quantity": quantity,
                **{
                    key: parse_cents(field(line, key))
                    for key in ("price", "tax", "subtotal", "total")
                },
            }
        )
    return field(order, "rootorderid", ""), {
        "accountid": uint(order, "accountid"),
        "culturecode": field(order, "culturecode", ""),
        "currencycode": field(order, "currencycode", ""),
        **{key: parse_cents(field(order, key)) for key in ("subtotal", "tax", "total")},
        "items": items,
    }
