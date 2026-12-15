"""Direct2Game SOAP request fields, bounded parsing and XML serialization."""

import math
import re
from datetime import UTC, datetime
from typing import Any
from xml.etree import ElementTree as ET

from core.contracts.gateway import Request, Response

NAMESPACE = "http://gamespy.net/commerce/2009/02"
SOAP = "http://schemas.xmlsoap.org/soap/envelope/"
PUBLIC = {
    "GetAllItems",
    "GetItemsByCategory",
    "GetItemDetails",
    "GetStoreAvailability",
    "GetStoreExtensionData",
}
ENDPOINTS = {
    "/catalogservice.svc": PUBLIC
    | {"GetDownloadInfo", "GetItemActivationData", "CheckForContentUpdates"},
    "/accountservice.svc": {"GetUserCreditCards"},
    "/purchaseservice.svc": {
        "GetOrderTotal",
        "PlaceOrder",
        "GetPlacedOrder",
        "GetPurchaseHistory",
    },
}
type Order = dict[str, Any]


def parse(request: Request) -> ET.Element:
    body = request.body.decode("utf-8")
    if "<!" in body or "\0" in body:
        raise ValueError("Invalid XML declaration")
    root = ET.fromstring(body)
    for idx, node in enumerate(root.iter()):
        if idx >= 16384:
            raise ValueError("Too many XML nodes")
        node.tag = node.tag.rsplit("}", 1)[-1]
    if root.tag == "Envelope":
        bodies = root.findall("Body")
        if len(bodies) != 1 or len(bodies[0]) != 1:
            raise ValueError("Expected a single SOAP operation")
        root = bodies[0][0]
    header = request.headers.get("soapaction", "").strip().strip('"').rsplit("/", 1)[-1]
    if root.tag not in ENDPOINTS[request.path] or (header and header != root.tag):
        raise ValueError("Invalid SOAPAction")
    return root


def child(parent: ET.Element, name: str) -> ET.Element:
    matches = parent.findall(name)
    if len(matches) != 1:
        raise ValueError("Missing or duplicate field")
    return matches[0]


def field(parent: ET.Element, name: str, default: str | None = None) -> str:
    if parent.find(name) is None and default is not None:
        return default
    node = child(parent, name)
    if len(node):
        raise ValueError("Expected a scalar")
    return (node.text or "").strip()


def number(parent: ET.Element, name: str) -> int:
    value = field(parent, name)
    if not re.fullmatch("[0-9]{1,10}", value) or int(value) > 0xFFFFFFFF:
        raise ValueError("Invalid integer")
    return int(value)


def flag(parent: ET.Element, name: str) -> bool:
    value = field(parent, name, "0").lower()
    if value not in ("true", "false", "1", "0"):
        raise ValueError("Invalid flag")
    return value in ("true", "1")


def installed(request: ET.Element) -> dict[tuple[int, int], float]:
    versions = {}
    for item in request.findall("downloadeditems/download"):
        version = float(field(item, "version"))
        if not math.isfinite(version) or abs(version) > 3.4028235e38:
            raise ValueError("Invalid download version")
        versions[number(item, "itemid"), number(item, "downloadurlid")] = version
    return versions


def checked(cents: int) -> int:
    if not -(2**63) <= cents < 2**63:
        raise ValueError("Monetary amount out of range")
    return cents


def parse_cents(value: str) -> int:
    if not value:
        return 0
    if not re.fullmatch(r"-?[0-9]+(?:\.[0-9]*)?", value):
        raise ValueError("Invalid monetary amount")
    whole, _, fraction = value.removeprefix("-").partition(".")
    amount = int(whole) * 100 + int((fraction + "00")[:2])
    return checked(-amount if value.startswith("-") else amount)


def money(amount: int) -> str:
    return f"{'-' if amount < 0 else ''}{abs(amount) // 100}.{abs(amount) % 100:02}"


def order_input(request: ET.Element) -> tuple[str, Order]:
    order = child(request, "order")
    lines = child(order, "orderitems").findall("orderitem")
    items = []
    ids = set()
    if not 1 <= len(lines) <= 256:
        raise ValueError("Invalid order size")
    for line in lines:
        item_id = number(line, "itemid")
        quantity = number(line, "quantity")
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
        "accountid": number(order, "accountid"),
        "culturecode": field(order, "culturecode", ""),
        "currencycode": field(order, "currencycode", ""),
        **{key: parse_cents(field(order, key)) for key in ("subtotal", "tax", "total")},
        "items": items,
    }


def time_string(date: datetime) -> str:
    return date.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def fields(parent: ET.Element, **values: object) -> None:
    for name, value in values.items():
        ET.SubElement(parent, name).text = str(value)


def collection(parent: ET.Element, name: str, count: int) -> ET.Element:
    node = ET.SubElement(parent, name)
    fields(node, count=count)
    return node


def pairs(parent: ET.Element, name: str, values: dict[str, str]) -> None:
    listing = collection(parent, name + "list", len(values))
    for key, value in sorted(values.items()):
        fields(ET.SubElement(listing, name), key=key, value=value)


def reply(
    action: str, data: ET.Element | None = None, code: int = 0, message: str = "Success"
) -> Response:
    envelope = ET.Element("soap:Envelope", {"xmlns:soap": SOAP})
    response = ET.SubElement(
        ET.SubElement(envelope, "soap:Body"), action + "Response", xmlns=NAMESPACE
    )
    result = ET.SubElement(response, action + "Result")
    fields(ET.SubElement(result, "status"), code=code, message=message)
    if data is not None:
        result.extend(data)
    return Response(
        headers={"content-type": "text/xml; charset=utf-8"},
        body=ET.tostring(
            envelope, encoding="utf-8", xml_declaration=True, short_empty_elements=False
        ),
    )
