"""Certificate and handshake settings for inbound TLS."""

from core.settings import runtime_options
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    FilePath,
    PositiveInt,
    TypeAdapter,
    model_validator,
)

type IdentityFiles = tuple[FilePath, FilePath]


class TlsConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    allow_legacy: bool = False
    default_identity: IdentityFiles | None = None
    modern_identity: IdentityFiles | None = None
    modern_host_certs: dict[str, IdentityFiles] = Field(default_factory=dict)
    host_certs: dict[str, IdentityFiles] = Field(default_factory=dict)
    tls_record_identity: IdentityFiles | None = None
    nds_identity: IdentityFiles | None = None
    sce_dnas_identity: IdentityFiles | None = None
    gamespy_identity: IdentityFiles | None = None

    client_hello_timeout_secs: PositiveInt = 5
    handshake_timeout_secs: PositiveInt = 10

    @model_validator(mode="after")
    def check_identity(self) -> Self:
        if self.allow_legacy and self.default_identity is None:
            raise ValueError("Legacy clients require a default certificate and key")
        if not (
            self.modern_identity or self.default_identity or self.modern_host_certs
        ):
            raise ValueError("TLS requires a certificate and private key")
        return self

    @classmethod
    def from_files(cls, name: str, *, allow_legacy: bool = False) -> Self:
        prefix = f"UNISPY_{name}_"
        cert = runtime_options.get(prefix + "TLS_CERT_FILE")
        key = runtime_options.get(prefix + "TLS_KEY_FILE")
        if not cert or not key:
            raise ValueError(f"TLS certificate and key required for {name}")
        legacy = allow_legacy and TypeAdapter(bool).validate_python(
            runtime_options.get(prefix + "ALLOW_LEGACY", "0")
        )
        return cls.model_validate(
            {"default_identity": (cert, key), "allow_legacy": legacy}
        )
