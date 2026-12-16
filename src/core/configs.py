import os
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator, Field
from .settings import documents, listeners

from .listener import ServerConfig as ServerConfig


class PostgreSql(BaseModel):
    server: str
    port: int
    database: str
    username: str
    password: str
    ssl_mode: str  # You might want to restrict this to specific values
    trust_server_cert: bool
    ssl_key: str | None = None  # Optional field for SSL key
    ssl_password: str | None = None  # Optional field for SSL password
    root_cert: str | None = None  # Optional field for root certificate

    @property
    def url(self) -> str:
        return f"postgresql://{self.username}:{self.password}@{self.server}:{self.port}/{self.database}?sslmode={self.ssl_mode}"


class RedisConfig(BaseModel):
    server: str
    port: int
    user: str
    password: str
    ssl: bool  # Use bool for SSL flag
    ssl_host: str | None = None  # Optional field for SSL host

    @property
    def url(self) -> str:
        if self.ssl:
            return f"rediss://{self.user}:{self.password}@{self.server}:{self.port}/0"
        else:
            return f"redis://{self.user}:{self.password}@{self.server}:{self.port}/0"


class LoggingConfig(BaseModel):
    path: str
    min_log_level: Literal["debug", "info", "warning", "error"]

    @field_validator("path", mode="before")
    def expand_user_path(cls, value):
        if "~" in value:
            return os.path.expanduser(value)
        return value


class BackendConfig(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True, extra="forbid")
    postgresql: PostgreSql
    redis: RedisConfig
    token_secret_key: str
    token_algorithm: str
    token_expire_time: int = 30
    is_check_public_ip: bool


class BackendEndpoint(BaseModel):
    url: str

    @property
    def http_url(self) -> str:
        return f"http://{self.url}"

    @property
    def ws_url(self) -> str:
        return f"ws://{self.url}"


class UnittestConfig(BaseModel):
    """
    unittest related config
    """

    is_raise_except: bool
    """
    whether raise exception after log it
    """
    is_collect_request: bool
    """
    only connect the request do not actually do anything
    """


class FrontendConfig(BaseModel):
    backend: BackendEndpoint


class UniSpyServerConfig(BaseModel):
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
    unittest: UnittestConfig

    @field_validator("servers")
    @classmethod
    def legacy_cdkey(cls, servers: dict[str, ServerConfig]):
        # Older configs reserved CDKey on the same port but never launched it.
        if "CDKey" in servers and "GCDKey" not in servers:
            servers["GCDKey"] = servers.pop("CDKey").model_copy(
                update={"server_name": "GCDKey"}
            )
        return servers


CONFIG = UniSpyServerConfig.model_validate(
    {
        "backend": documents.get("backend"),
        "frontend": documents.get("frontend"),
        "servers": listeners,
        **documents["logging"],
    }
)
