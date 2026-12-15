from typing import Literal

from pydantic import Field

from core.contracts.gateway import Message


class Command(Message):
    tag: Literal[
        "BMMA",
        "BMCA",
        "BMCC",
        "BMPA",
        "BMAU",
        "BMST",
        "BMSU",
        "BMMO",
        "BMHB",
        "BMDC",
        "BMBA",
        "BMBC",
        "BMBE",
        "BMBI",
        "BMFG",
    ]
    port: int = Field(default=0, ge=0, le=65535)
    name: str = Field(default="", max_length=256)
    buddy: str = Field(default="", max_length=256)
    email: str = Field(default="", max_length=1024)
    digest: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$", repr=False)
    salt: bytes = Field(default=b"", repr=False)
    proof: bytes = Field(default=b"", repr=False)
    keys: list[str] = Field(default_factory=list)
    value: int = Field(default=0, ge=0, le=65535)
    shutdown: bool = False
    changes: dict[
        Literal["platform", "gametype", "build", "gamespy", "expansion", "modulename"],
        int | str,
    ] = Field(default_factory=dict)
