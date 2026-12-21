"""Optional BFMC clan notifications sent to authenticated GP sessions."""

import hmac
import time

from core.contracts.presence_connection_manager.clan import ClanNotice as Notice
from core.settings import runtime_options, signing_key


def enabled() -> bool:
    return runtime_options.get("UNISPY_BFMC_NOTIFICATIONS", "").lower() in (
        "1",
        "true",
        "yes",
    )


def authorization() -> str:
    # Use separate HMAC contexts for listener access and event integrity.
    return (
        "Bearer " + hmac.digest(signing_key("BFMC"), b"bfmc-listener", "sha256").hex()
    )


class ClanNotice(Notice):
    def signed(self) -> str:
        data = self.model_dump_json()
        digest = hmac.digest(
            signing_key("BFMC"), b"bfmc-event:" + data.encode(), "sha256"
        )
        return digest.hex() + "." + data

    @classmethod
    def verified(cls, envelope: str) -> "ClanNotice":
        signature, _, data = envelope.partition(".")
        digest = hmac.digest(
            signing_key("BFMC"), b"bfmc-event:" + data.encode(), "sha256"
        )
        if not hmac.compare_digest(signature.encode(), digest.hex().encode()):
            raise ValueError("Untrusted clan message")
        notice = cls.model_validate_json(data)
        if abs(time.time() - notice.timestamp) > 30:
            raise ValueError("Stale clan message")
        return notice
