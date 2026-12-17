def exchange(name, request, path, post):
    envelope = request.model_dump(mode="json")
    from . import rankings

    return rankings.exchange(request, path, post)
