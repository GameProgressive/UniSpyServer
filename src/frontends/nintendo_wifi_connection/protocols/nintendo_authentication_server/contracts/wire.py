def exchange(name, request, path, post):
    envelope = request.model_dump(mode="json")
    from core.contracts.nintendo_wifi_connection.form import decode_dwc_form

    del envelope["body"]
    if request.method == "POST":
        try:
            envelope["fields"] = decode_dwc_form(request.body)
        except ValueError:
            envelope["fields"] = None
    reply = post(path, envelope)
    if reply.status == 200 and (envelope.get("fields") or {}).get("action") == "login":
        from frontends.verification.local import remember

        try:
            grant = decode_dwc_form(reply.body)
        except ValueError:
            return reply
        if grant.get("returncd") == "001":
            remember("partner", grant.get("token", ""), grant.get("challenge", ""))
    return reply
