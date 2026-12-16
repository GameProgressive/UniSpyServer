import ssl

from .config import EdgeConfig, IdentityFiles


def _context(files: IdentityFiles | None) -> ssl.SSLContext:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.options |= ssl.OP_NO_RENEGOTIATION
    if files is not None:
        # An encrypted key must fail on startup instead of waiting for a prompt.
        context.load_cert_chain(*files, password=lambda: b"")
    return context


def modern_context(config: EdgeConfig) -> ssl.SSLContext:
    contexts = {
        name: _context(files) for name, files in config.modern_host_certs.items()
    }
    files = config.modern_identity or config.default_identity
    try:
        root = _context(files)
    except ssl.SSLError:
        if not config.allow_legacy or config.modern_identity is not None:
            raise
        # Console certificates can be unsuitable for the modern TLS stack.
        root = _context(None)
        files = None

    def select_cert(client, host, _initial):
        context = contexts.get(host.lower().removesuffix(".")) if host else None
        if context:
            client.context = context
        elif files is None:
            return ssl.ALERT_DESCRIPTION_UNRECOGNIZED_NAME
        return None

    root.sni_callback = select_cert
    return root
