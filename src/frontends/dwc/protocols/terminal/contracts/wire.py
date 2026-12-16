def exchange(name, request, path, post):
    envelope = request.model_dump(mode="json")
    from . import terminal

    del envelope["body"]
    return terminal.exchange(
        request,
        lambda data: post(path, dict(envelope, data=data.model_dump(mode="json"))),
    )
