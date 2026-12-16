"""Optional BFMC clan notifications sent to authenticated GP sessions."""

from core.settings import runtime_options
import hmac
import time

from pydantic import BaseModel, Field, PositiveInt, field_validator

from core.contracts.listeners import rpc_token


def enabled() -> bool:
    return runtime_options.get("UNISPY_BFMC_NOTIFICATIONS", "").lower() in (
        "1",
        "true",
        "yes",
    )


def authorization() -> str:
    # Derive a credential with no authority to call general gateway methods.
    return (
        "Bearer " + hmac.digest(rpc_token().encode(), b"bfmc-listener", "sha256").hex()
    )


class ClanNotice(BaseModel):
    sender: PositiveInt
    namespace: int
    recipients: list[PositiveInt] = Field(min_length=1, max_length=256)
    message: str = Field(max_length=4128)
    timestamp: int = Field(default_factory=lambda: int(time.time()))

    @field_validator("message")
    @classmethod
    def safe(cls, value: str) -> str:
        if not value.isascii() or "\\" in value or "\0" in value:
            raise ValueError("Invalid GP message")
        return value

    def signed(self) -> str:
        data = self.model_dump_json()
        digest = hmac.digest(
            rpc_token().encode(), b"bfmc-event:" + data.encode(), "sha256"
        )
        return digest.hex() + "." + data

    @classmethod
    def verified(cls, envelope: str) -> "ClanNotice":
        signature, _, data = envelope.partition(".")
        digest = hmac.digest(
            rpc_token().encode(), b"bfmc-event:" + data.encode(), "sha256"
        )
        if not hmac.compare_digest(signature.encode(), digest.hex().encode()):
            raise ValueError("Untrusted clan message")
        notice = cls.model_validate_json(data)
        if abs(time.time() - notice.timestamp) > 30:
            raise ValueError("Stale clan message")
        return notice
