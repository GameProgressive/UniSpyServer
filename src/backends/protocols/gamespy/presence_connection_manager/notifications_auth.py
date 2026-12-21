import hmac
import time

from core.contracts.presence_connection_manager.social import BuddyEvent
from core.settings import runtime_options, signing_key


def enabled() -> bool:
    return bool(runtime_options.get("UNISPY_GPCM_SIGNING_KEY"))


def authorization() -> str:
    return "Bearer " + hmac.digest(signing_key("GPCM"), b"gp-listener", "sha256").hex()


def signed(event: BuddyEvent) -> str:
    body = event.model_dump_json()
    return (
        hmac.digest(signing_key("GPCM"), b"gp-event:" + body.encode(), "sha256").hex()
        + "."
        + body
    )


def verified(message: str) -> BuddyEvent:
    digest, _, body = message.partition(".")
    expected = hmac.digest(
        signing_key("GPCM"), b"gp-event:" + body.encode(), "sha256"
    ).hex()
    if not hmac.compare_digest(digest.encode(), expected.encode()):
        raise ValueError("Invalid GP event")
    event = BuddyEvent.model_validate_json(body)
    if abs(time.time() - event.timestamp) > 30:
        raise ValueError("Stale GP event")
    return event
