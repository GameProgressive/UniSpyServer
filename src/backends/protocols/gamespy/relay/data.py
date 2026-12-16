"""Apply the configured GameSpy NAT negotiation mode to peer grants."""

import core.contracts.relay_requests as fnt
from backends.services.relay.authorization import issue_grant
from core.settings import runtime_options


def authorize(request: fnt.PathRequest) -> str:
    if runtime_options.get("UNISPY_NATNEG_MODE", "auto") != "auto":
        return ""
    return issue_grant(request)
