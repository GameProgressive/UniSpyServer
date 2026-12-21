"""Exchange only sealed account records and independent grants with storage."""

from core.configs import CONFIG
from frontends.library.network.backend_client import backend
from frontends.library.passwords import enroll, unlock


def account(info, candidate, *, create=None, registration=None, **selector):
    service = "nwn" if selector.get("nwn") else "gamespy"
    if selector.get("channel"):
        service = "chat"
    if not isinstance(candidate, str) or not candidate:
        return ""
    status, result = backend.post_json(
        f"{CONFIG.frontend.backend.http_url}/GameSpy/AccountEnvelope",
        json={"info": info, "data": selector},
    )
    if status != 200:
        raise ValueError("Account lookup unavailable")
    if result["remote"] and create is not None and service == "gamespy":
        if registration is None:
            return ""
        from frontends.gamespy.library.extentions.password_encoder import decode

        fields = getattr(registration, "request_dict", None) or {}
        code = next(
            (decode(fields[k]) for k in ("passwordenc", "passenc") if k in fields),
            fields.get("pass", fields.get("password", "")),
        )
        return code if len(code) == 6 and code.isascii() and code.isdigit() else ""
    records = result["envelopes"]
    if not records and create is not None:
        grant, create["grant_envelope"] = enroll(service, candidate.encode())
        return grant
    for value in records:
        grant = unlock(service, candidate.encode(), value)
        if grant:
            return grant
    return ""


def prepare(info, data, request):
    from core.contracts.presence_search_player import requests as search
    from core.contracts.presence_connection_manager import requests as presence
    from core.contracts.chat import requests as chat
    from core.contracts.web_services.auth import requests as web
    from core.contracts.game_status import requests as stats

    import secrets

    if isinstance(request, search.CheckRequest):
        from frontends.library.network.frontend_token import grant

        from frontends.library.network.traffic import _current

        client = _current.get()
        if (
            getattr(client, "player_context", None)
            if CONFIG.frontend.deployment == "shared"
            else grant.personal
        ) or (CONFIG.frontend.deployment == "shared" and request.login_ticket):
            data["password"] = ""
            data["request_dict"] = {}
            return
    if isinstance(request, stats.AuthGameRequest):
        data["issued_token"] = str(secrets.randbelow(2**31 - 1) + 1)
        return
    if isinstance(request, presence.LoginRequest):
        from frontends.gamespy.library.gp_tickets import issue

        data["issued_token"] = issue()
    if isinstance(
        request,
        (
            web.CreateUserAccountRequest,
            web.LoginProfileRequest,
            web.LoginUniqueNickRequest,
            web.LoginRemoteAuthRequest,
        ),
    ):
        data["issued_token"] = secrets.token_hex(16)

    if isinstance(request, (search.NewUserRequest, web.CreateUserAccountRequest)):
        data["password"] = account(
            info,
            request.password,
            email=request.email,
            create=data,
            registration=request,
        )
        if CONFIG.frontend.backend.secure and isinstance(
            request, search.NewUserRequest
        ):
            info["authenticator"] = data["password"]
            data["password"] = ""
    elif isinstance(
        request, (search.CheckRequest, search.NicksRequest, web.LoginProfileRequest)
    ):
        data["password"] = account(info, request.password, email=request.email)
    elif isinstance(
        request,
        (web.LoginRemoteAuthRequest, search.PMatchRequest, search.ProfileListRequest),
    ):
        data["request_dict"] = {}
    elif isinstance(request, web.LoginUniqueNickRequest):
        data["password"] = account(
            info,
            request.password,
            nick=request.uniquenick,
            namespace=request.namespace_id,
        )
    elif isinstance(request, presence.LoginRequest):
        if (
            CONFIG.frontend.deployment == "shared"
            and request.auth_token
            and not request.local_candidate
        ):
            raise ValueError("Missing verified partner proof")
        if request.local_candidate and not request.auth_token:
            data["local_candidate"] = account(
                info,
                request.local_candidate,
                email=request.email or "",
                nick=request.unique_nick or "",
                namespace=request.namespace_id,
            )
    elif isinstance(request, presence.SocialRequest):
        if request.password_hash:
            data["password_hash"], data["grant_envelope"] = enroll(
                "gamespy", request.password_hash.encode()
            )
    elif isinstance(request, chat.JoinRequest) and request.password:
        data["password"] = (
            account(info, request.password, channel=request.channel_name, create=data)
            or None
        )
        data["irc"]["params"] = [request.channel_name]
    elif isinstance(request, chat.ControlRequest) and request.properties.fields.get(
        "password"
    ):
        props = data["properties"]["fields"]
        props["password"], data["properties"]["grant_envelope"] = enroll(
            "chat", props["password"].encode()
        )
    elif isinstance(request, chat.LoginRequest):
        data["password_hash"] = account(
            info,
            request.password_hash,
            email=data.get("email") or "",
            nick=data.get("unique_nick") or "",
            namespace=data.get("namespace_id"),
        )
        data["irc"]["params"][2] = ""
    elif isinstance(request, chat.LoginPreAuthRequest):
        data["irc"]["params"][1] = ""
    elif isinstance(request, stats.UpdateGameRequest):
        data["candidates"] = {
            pid: account(info, secret, profile=int(pid), stats=True)
            for pid, secret in (request.candidates or {}).items()
        }
    else:
        return
    if "request_dict" in data:
        data["request_dict"] = {}


def prepare_packet(info, data):
    if data.get("listener") == "NWMaster" and data.get("digest"):
        data["digest"] = (
            account(
                info,
                data["digest"],
                nwn=data["name"],
                create=data if data["action"] == "create_account" else None,
            )
            or None
        )
    elif data.get("listener") == "Arcade":
        params = data.get("params") or {}
        for key in ("ppass", "passmd5"):
            if params.get(key):
                pid = params.get("pid", "")
                params[key] = (
                    account(info, params[key].lower(), profile=int(pid))
                    if pid.isdecimal() and len(pid) <= 10
                    else ""
                )
    elif data.get("listener") == "PublicAPI" and data.get("claim"):
        claim = data["claim"]
        claim["password_hash"] = account(
            info, claim["password_hash"], nick=claim.get("uniquenick", "")
        )
