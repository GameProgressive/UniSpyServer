from enum import Enum
from typing import Generic, TypeVar

from pydantic import Field

import core.contracts.base as core

WebCommand = TypeVar("WebCommand", bound=str)


class RequestBase(core.RequestBase, Generic[core.Raw, core.Command, WebCommand]):
    session_token: str | None = Field(default=None, repr=False)
    competition: bool = False
    # The generic protocol base requires this attribute locally, never on the wire.
    raw_request: core.HttpData = Field(
        default_factory=lambda: core.HttpData(path=None, headers=None, body=""),
        repr=False,
        exclude=True,
    )
    command_name: WebCommand


ResultCommand = TypeVar("ResultCommand", bound=Enum)


class ResultBase(core.ResultBase, Generic[ResultCommand]):
    headers: dict[str, object]
    command_name: ResultCommand
    pass
