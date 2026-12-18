import os
from typing import Literal
from urllib.parse import urlsplit

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PrivateAttr,
    SecretStr,
    field_validator,
    model_validator,
)

from . import CONFIG_DIR
from .listener import ServerConfig as ServerConfig
from .module_settings import ProtocolSettings
from .settings import documents, listeners, modules


class PostgreSql(BaseModel):
    server: str
    port: int
    database: str
    username: str
    password: str
    ssl_mode: str  # You might want to restrict this to specific values

    @property
    def url(self) -> str:
        return f"postgresql://{self.username}:{self.password}@{self.server}:{self.port}/{self.database}?sslmode={self.ssl_mode}"


class LoggingConfig(BaseModel):
    path: str
    min_log_level: Literal["debug", "info", "warning", "error"]

    @field_validator("path", mode="before")
    def expand_user_path(cls, value):
        if "~" in value:
            return os.path.expanduser(value)
        return value


class AuthenticationConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)
    mode: Literal["local", "unispynet"] = "local"
    origin: str = ""
    timeout: float = Field(default=5, gt=0, le=60)
    _key: SecretStr | None = PrivateAttr(default=None)

    @model_validator(mode="after")
    def validate_provider(self):
        if self.mode == "local":
            return self
        url = urlsplit(self.origin)
        if (
            not url.hostname
            or url.username is not None
            or url.query
            or url.fragment
            or url.path not in ("", "/")
            or url.port == 0
            or (
                url.scheme != "https"
                and not (
                    url.scheme == "http"
                    and url.hostname in {"localhost", "127.0.0.1", "::1"}
                )
            )
        ):
            raise ValueError("UniSpyNet requires an HTTPS origin or loopback HTTP")
        try:
            key = (
                (CONFIG_DIR.parent / "credentials" / "common" / "unispynet.key")
                .read_text(encoding="ascii")
                .strip()
            )
        except (OSError, UnicodeError):
            raise ValueError("Cannot read backend unispynet.key") from None
        if len(key) < 32 or not key.isprintable():
            raise ValueError("Invalid backend unispynet.key")
        self._key = SecretStr(key)
        return self

    @property
    def backend_key(self) -> str:
        if self._key is None:
            raise RuntimeError("UniSpyNet is disabled")
        return self._key.get_secret_value()


class BackendConfig(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True, extra="forbid")
    authentication: AuthenticationConfig = Field(default_factory=AuthenticationConfig)
    postgresql: PostgreSql
    is_check_public_ip: bool


class BackendEndpoint(BaseModel):
    url: str
    mode: Literal["local", "unispynet"] = "local"
    ca_file: str | None = None

    @field_validator("url")
    @classmethod
    def host_port(cls, value):
        url = urlsplit("//" + value)
        if (
            not url.hostname
            or url.username is not None
            or url.path
            or url.query
            or url.fragment
            or url.port == 0
        ):
            raise ValueError("Provide the backend host and optional port")
        return value

    @property
    def secure(self) -> bool:
        return self.mode == "unispynet"

    @property
    def http_url(self) -> str:
        return ("https://" if self.secure else "http://") + self.url

    @property
    def ws_url(self) -> str:
        return ("wss://" if self.secure else "ws://") + self.url


class UnittestConfig(BaseModel):
    """
    unittest related config
    """

    is_raise_except: bool = False
    """
    whether raise exception after log it
    """
    is_collect_request: bool = False
    """
    only connect the request do not actually do anything
    """


class RecorderConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    enabled: bool = False
    directory: str = Field(default="~/.unispy/traces", min_length=1)
    services: tuple[str, ...] = ()
    max_bytes: int = Field(default=10485760, ge=4096, le=1073741824)
    backups: int = Field(default=3, ge=1, le=20)


class FrontendConfig(BaseModel):
    protocol_recorder: RecorderConfig = Field(default_factory=RecorderConfig)
    backend: BackendEndpoint
    peerchat: str | None = None


class UniSpyServerConfig(ProtocolSettings):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    private: BackendConfig | None = Field(default=None, alias="backend", repr=False)
    client: FrontendConfig | None = Field(default=None, alias="frontend")

    @property
    def backend(self) -> BackendConfig:
        if self.private is None:
            raise RuntimeError("backend.json is required by the backend")
        return self.private

    @property
    def frontend(self) -> FrontendConfig:
        if self.client is None:
            raise RuntimeError("frontend.json is required by the frontend")
        return self.client

    servers: dict[str, ServerConfig]
    logging: LoggingConfig
    unittest: UnittestConfig = Field(default_factory=UnittestConfig)

    @field_validator("servers")
    @classmethod
    def legacy_cdkey(cls, servers: dict[str, ServerConfig]):
        # Normalize legacy listener names before starting the service.
        if "GCDKey" in servers:
            if "CDKey" in servers:
                raise ValueError("Duplicate CDKey listener")
            servers["CDKey"] = servers.pop("GCDKey").model_copy(
                update={"server_name": "CDKey"}
            )
        return servers


CONFIG = UniSpyServerConfig.model_validate(
    {
        **dict(modules),
        "backend": documents.get("backend"),
        "frontend": documents.get("frontend"),
        "servers": listeners,
        **documents["logging"],
        **documents.get("unittest", {}),
    }
)
