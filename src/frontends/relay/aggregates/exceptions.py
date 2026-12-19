ERRORS = {
    KeyError: ("no such session", 404),
    ValueError: ("invalid request", 400),
    OSError: ("relay unavailable", 503),
}
