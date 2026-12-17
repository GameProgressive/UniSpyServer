import re
from typing import Literal

from pydantic import BaseModel, Field

from core.contracts import gateway
from core.contracts.soap import AuthenticatedCommand


class OrderItem(BaseModel):
    itemid: int
    externalid: str
    name: str
    quantity: int = Field(gt=0, le=0xFFFFFFFF)
    price: int
    tax: int
    subtotal: int
    total: int


class Order(BaseModel):
    accountid: int
    culturecode: str
    currencycode: str
    subtotal: int
    tax: int
    total: int
    items: list[OrderItem] = Field(min_length=1, max_length=256)


class Direct2GameCommand(AuthenticatedCommand):
    version: int | None = Field(default=None, ge=0, le=0xFFFFFFFF)
    region: str = ""
    access_token: str = Field(default="", repr=False)
    item_id: int | None = Field(default=None, ge=0, le=0xFFFFFFFF)
    category: str | None = None
    root_order_id: str = ""
    order: Order | None = None
    file_id: int = Field(default=0, ge=0, le=0xFFFFFFFF)
    package_id: int = Field(default=0, ge=0, le=0xFFFFFFFF)
    valid_only: bool = False
    required_only: bool = False
    downloads: list[tuple[int, int, float]] = Field(default_factory=list)


class Direct2GameRequest(gateway.Request):
    command: Direct2GameCommand
    listener: Literal["Direct2Game"] = "Direct2Game"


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
