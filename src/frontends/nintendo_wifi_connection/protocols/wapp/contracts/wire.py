def exchange(name, request, path, post):
    envelope = request.model_dump(mode="json")
    return post(path, envelope)
