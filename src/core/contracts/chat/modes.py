"""Channel policy contracts independent of the client protocol."""

from typing import Self

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from .enums import ChannelMemberMode, ChannelMemberRole, ChannelMode, ModeOperation


class ModeChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    grant_envelope: str | None = Field(default=None, repr=False)
    operation: ModeOperation
    mode: ChannelMode | ChannelMemberRole | ChannelMemberMode
    value: str | StrictInt | None = Field(default=None, repr=False)

    @model_validator(mode="after")
    def validate_argument(self) -> Self:
        member = isinstance(self.mode, (ChannelMemberRole, ChannelMemberMode))
        adding = self.operation == ModeOperation.ADD
        if adding and self.mode == ChannelMode.USER_LIMIT:
            if type(self.value) is not int or not 0 < self.value <= 2147483647:
                raise ValueError("Invalid channel capacity")
        elif member or (adding and self.mode == ChannelMode.PASSWORD_PROTECTED):
            if not isinstance(self.value, str) or not self.value.strip():
                raise ValueError("Missing mode argument")
        elif self.value is not None:
            raise ValueError("Unexpected mode argument")
        return self


class ChannelModeCommand(BaseModel):
    """No changes means a read. A non-empty list is one atomic mutation."""

    model_config = ConfigDict(extra="forbid")
    channel_name: str = Field(min_length=1)
    changes: list[ModeChange] = Field(default_factory=list)


class PolicyProperties(BaseModel):
    grant_envelope: str | None = Field(default=None, repr=False)
    model_config = ConfigDict(extra="forbid")
    fields: dict[str, str] = Field(default_factory=dict, repr=False)
    modes: list[ChannelMode | ChannelMemberMode | ChannelMemberRole] = Field(
        default_factory=list
    )
