import os
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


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


class ServerConfig(BaseModel):
    protocol: str = Field(default="gamespy", pattern=r"^[a-z][a-z0-9_]{0,31}$")
    server_id: UUID
    server_name: str
    listening_address: str
    listening_port: int  # Ensures listening_port is between 1 and 65535


class LoggingConfig(BaseModel):
    path: str
    min_log_level: Literal["debug", "info", "warning", "error"]

    @field_validator("path", mode="before")
    def expand_user_path(cls, value):
        if "~" in value:
            return os.path.expanduser(value)
        return value


class BackendConfig(BaseModel):
    url: str
    token_secret_key: str
    token_algorithm: str
    token_expire_time: int = 30
    is_check_public_ip: bool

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


class UniSpyServerConfig(BaseModel):
    postgresql: PostgreSql
    redis: RedisConfig
    backend: BackendConfig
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


unispy_config = os.environ.get("UNISPY_CONFIG")
default_config = "../common/config.json"
if unispy_config is None:
    unispy_config = default_config
    # raise Exception(
    #     "Unispy server config not found, you should set the UNISPY_CONFIG in the system enviroment."
    # )
if not os.path.exists(unispy_config):
    raise FileNotFoundError(
        "UniSpy server config file not found, check UNISPY_CONFIG path."
    )
with open(unispy_config, "r") as f:
    import json

    config = json.load(f)
CONFIG = UniSpyServerConfig.model_validate(config)

if __name__ == "__main__":
    pass
