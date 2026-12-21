from typing import Literal

from pydantic import Field

from .gateway import Message


class Command(Message):
    action: Literal[
        "challenge",
        "availability",
        "create_account",
        "login",
        "authorize_keys",
        "server_status",
        "update_server",
        "update_module",
        "heartbeat",
        "disconnect",
        "add_buddy",
        "remove_buddy",
        "list_buddies",
        "get_flag",
        "set_flag",
    ]
    port: int = Field(default=0, ge=0, le=65535)
    name: str = Field(default="", max_length=256)
    contact_cost: int = Field(default=0, ge=0)
    contact_budget: int = Field(default=0, ge=0)
    buddy: str = Field(default="", max_length=256)
    email: str = Field(default="", max_length=1024)
    grant_envelope: str = Field(default="", repr=False)
    digest: str | None = Field(default=None, repr=False)
    keys: list[str] = Field(default_factory=list)
    value: int = Field(default=0, ge=0, le=65535)
    shutdown: bool = False
    changes: dict[
        Literal["platform", "gametype", "build", "gamespy", "expansion", "modulename"],
        int | str,
    ] = Field(default_factory=dict)
