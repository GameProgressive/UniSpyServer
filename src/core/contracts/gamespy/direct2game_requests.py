from typing import Literal

from pydantic import BaseModel, Field

from core.contracts import gateway
from core.contracts.soap import AuthenticatedCommand, SoapDebug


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


class Direct2GameRequest(gateway.FlatRequest, Direct2GameCommand):
    debug_request: SoapDebug | None = Field(default=None, repr=False)
    listener: Literal["Direct2Game"] = "Direct2Game"


MIN_CENTS = -(2**63)
MAX_CENTS = 2**63 - 1
