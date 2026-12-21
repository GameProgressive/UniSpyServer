def exchange(name, request, path, post):
    envelope = request.model_dump(mode="json")
    from core.contracts.nintendo_wifi_connection.form import decode_dwc_form

    del envelope["body"]
    if request.method == "POST":
        try:
            envelope["fields"] = decode_dwc_form(request.body)
        except ValueError:
            envelope["fields"] = None
    import secrets

    login = (envelope.get("fields") or {}).get("action", "").strip().lower() == "login"
    if login:
        envelope["partner_grant"] = secrets.token_urlsafe(24)
    reply = post(path, envelope)
    if reply.status == 200 and login:
        from frontends.verification.local import remember

        try:
            grant = decode_dwc_form(reply.body)
        except ValueError:
            return reply
        if grant.get("returncd") == "001":
            from core.contracts.nintendo_wifi_connection.form import encode_dwc_form

            grant["challenge"] = secrets.token_hex(4)
            remember("partner_grant", grant["token"], envelope["partner_grant"])
            remember("partner", grant["token"], grant["challenge"])
            reply.body = encode_dwc_form(grant)
    return reply
