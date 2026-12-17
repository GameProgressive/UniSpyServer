def exchange(name, request, path, post):
    return post(path, request.model_dump(mode="json"))
