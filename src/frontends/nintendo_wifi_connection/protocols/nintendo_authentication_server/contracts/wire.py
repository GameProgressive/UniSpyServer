def exchange(name, request, path, post):
    envelope = request.model_dump(mode="json")
    from core.contracts.nintendo_wifi_connection.form import decode_dwc_form

    del envelope["body"]
    if request.method == "POST":
        try:
            envelope["fields"] = decode_dwc_form(request.body)
        except ValueError:
            envelope["fields"] = None
    return post(path, envelope)
