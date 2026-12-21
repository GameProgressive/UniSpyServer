from enum import Enum
from typing import Generic, TypeVar

from pydantic import Field

import core.contracts.base as core

WebCommand = TypeVar("WebCommand", bound=str)


class RequestBase(core.RequestBase, Generic[core.Raw, core.Command, WebCommand]):
    session_token: str | None = Field(default=None, repr=False)
    competition: bool = False
    raw_request: core.HttpData = Field(repr=False)
    request_dict: dict[str, object] = Field(repr=False)
    command_name: WebCommand

    @property
    def str_mapping(self) -> dict[str, str]:
        """
        type checking trick
        """
        return self.request_dict  # type: ignore

    @property
    def int_mapping(self) -> dict[str, int]:
        """
        type checking trick
        """
        return self.request_dict  # type: ignore

    @property
    def list_mapping(self) -> dict[str, list]:
        """
        type checking trick
        """
        return self.request_dict  # type: ignore

    @property
    def dict_mapping(self) -> dict[str, dict]:
        """
        type checking trick
        """
        return self.request_dict  # type: ignore


ResultCommand = TypeVar("ResultCommand", bound=Enum)


class ResultBase(core.ResultBase, Generic[ResultCommand]):
    headers: dict[str, object]
    command_name: ResultCommand
    pass
