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
