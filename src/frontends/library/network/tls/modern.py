import ssl

from .config import TlsConfig


def modern_context(config: TlsConfig) -> ssl.SSLContext:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.options |= ssl.OP_NO_RENEGOTIATION
    # Never prompt for a password during unattended startup.
    try:
        context.load_cert_chain(*config.default_identity, password=lambda: b"")
    except ssl.SSLError as exc:
        # A console-only RSA certificate may be too small for OpenSSL.
        # Leave modern TLS without an identity instead of relaxing its policy.
        if not config.allow_legacy or exc.reason != "EE_KEY_TOO_SMALL":
            raise
    return context
