def exchange(name, request, path, post):
    envelope = request.model_dump(mode="json")
    from .mail import prepare

    return post(path, prepare(request))
