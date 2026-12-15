"""Exercise handler lifecycle without committing the test transaction."""


def in_session(handler_type, request_type):
    def run(db, request):
        handler = handler_type(
            request_type.model_validate(request, from_attributes=True)
        )
        handler.handle_in_session(db)
        return handler.response.result

    return run
