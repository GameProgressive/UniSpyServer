"""Certificate and handshake settings for inbound TLS."""

from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    FilePath,
    PositiveInt,
    TypeAdapter,
)

from core.settings import runtime_options

from .identity import identity_files

type IdentityFiles = tuple[FilePath, FilePath]


class TlsConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    allow_legacy: bool = False
    default_identity: IdentityFiles
    client_hello_timeout_secs: PositiveInt = 5
    handshake_timeout_secs: PositiveInt = 10

    @classmethod
    def shared(cls, name: str, *, allow_legacy: bool = False) -> Self:
        prefix = f"UNISPY_{name}_"
        legacy = allow_legacy and TypeAdapter(bool).validate_python(
            runtime_options.get(prefix + "ALLOW_LEGACY", "0")
        )
        return cls.model_validate(
            {"default_identity": identity_files(), "allow_legacy": legacy}
        )
