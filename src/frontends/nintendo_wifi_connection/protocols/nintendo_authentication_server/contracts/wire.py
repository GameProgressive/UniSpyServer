import re

_ALPHABET = "0123456789abcdefghijklmnopqrstuv"
_BRANCH = re.compile("[A-Za-z0-9]{11}")


def dwc_user_name(userid: int, gsbrcd: str) -> str:
    """DWC uses a padded nine-digit base32 ID plus the game's branch code."""
    if not 0 <= userid < (1 << 43) or not _BRANCH.fullmatch(gsbrcd):
        raise ValueError("Invalid DWC identity")
    return (
        "".join(_ALPHABET[(userid >> shift) & 31] for shift in range(40, -1, -5))
        + gsbrcd
    )


def exchange(name, request, path, post):
    envelope = request.model_dump(mode="json")
    envelope["operation"] = path.rsplit("/", 1)[-1].removesuffix("Handler")
    from frontends.nintendo_wifi_connection.library.form import decode_dwc_form

    del envelope["body"]
    if request.method == "POST":
        try:
            envelope["fields"] = decode_dwc_form(request.body)
        except ValueError:
            envelope["fields"] = None
    import secrets
    from datetime import datetime

    from core.contracts.nintendo_wifi_connection.http import Response

    if len(request.body) > 16 * 1024:
        return Response(status=413)
    if request.path == "/" and request.method not in ("GET", "HEAD"):
        return Response(status=405)
    if request.path not in ("/", "/ac", "/pr"):
        return Response(status=404)
    if request.path != "/" and request.method != "POST":
        return Response(status=405)
    if request.method == "POST" and envelope.get("fields") is None:
        return Response(status=400, body=b"invalid form body")
    fields = envelope.get("fields") or {}
    if request.path == "/pr":
        envelope.update(
            account_action="filter",
            words=fields["words"].split("\t") if fields.get("words") else [],
            fields={},
        )
    elif request.path == "/":
        envelope["account_action"] = "health"
    else:
        raw = fields.pop("passwd", "")
        fields = {k: v.strip() for k, v in fields.items() if v.strip()}
        action = fields.get("action", "").lower()
        op = {"acctcreate": "create", "svcloc": "locate", "login": "login"}.get(
            action, "unknown"
        )
        uid = fields.get("userid", "")
        branch = fields.get("gsbrcd", "")
        game = fields.get("gamecd", "") or (
            branch[:4] if _BRANCH.fullmatch(branch) else ""
        )
        profile = fields.get("profileid", "")
        profile = int(profile) if re.fullmatch("[0-9]{1,10}", profile) else 0
        if op in ("login", "locate") and (
            not re.fullmatch("[0-9]{1,20}", uid)
            or not re.fullmatch("[A-Za-z0-9]{4}", game)
            or any("\x00" in v for v in fields.values())
        ):
            op = "invalid"
        svc = fields.get("svc")
        envelope.update(
            account_action=op,
            user_id=int(uid) if op in ("login", "locate") else 0,
            game_code=game,
            profile_id=profile if profile < 2**32 else 0,
            needs_host=svc in ("9000", "9001"),
            service_token=svc != "9000",
            service_host=request.headers.get("host", "").partition(",")[0].strip(),
        )
        if re.fullmatch("[0-9]{12}", fields.get("devtime", "")):
            try:
                envelope["login_day"] = (
                    datetime.strptime(fields["devtime"], "%y%m%d%H%M%S")
                    .timetuple()
                    .tm_yday
                    - 1
                )
            except ValueError:
                pass
        envelope["fields"] = dict(fields, passwd=raw)
    envelope["issued_token"] = secrets.token_hex(16)
    login = (envelope.get("fields") or {}).get("action", "").strip().lower() == "login"
    if login:
        fields = envelope["fields"]
        try:
            envelope["profile_name"] = dwc_user_name(
                int(fields.get("userid", "")), fields.get("gsbrcd", "").strip()
            )
        except ValueError:
            envelope["profile_name"] = ""
        envelope["partner_grant"] = secrets.token_urlsafe(24)
    reply = post(path, envelope)
    if reply.status == 200 and login:
        from frontends.verification.local import remember

        try:
            grant = decode_dwc_form(reply.body)
        except ValueError:
            return reply
        if grant.get("returncd") == "001":
            from frontends.nintendo_wifi_connection.library.form import encode_dwc_form

            grant["challenge"] = secrets.token_hex(4)
            remember("partner_grant", grant["token"], envelope["partner_grant"])
            remember("partner", grant["token"], grant["challenge"])
            reply.body = encode_dwc_form(grant)
    return reply
