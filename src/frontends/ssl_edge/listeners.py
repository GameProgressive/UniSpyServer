"""Select certificates for optional encrypted protocol listeners."""

import os

from pydantic import TypeAdapter

from core.contracts.listeners import Endpoint
from frontends.library.network.tls.acceptor import TlsAcceptor
from frontends.library.network.tls.config import EdgeConfig


def tls_for(endpoint: Endpoint) -> TlsAcceptor | None:
    if endpoint.transport == "np":
        cert, key = (
            os.getenv("UNISPY_NP_TLS_CERT", ""),
            os.getenv("UNISPY_NP_TLS_KEY", ""),
        )
        legacy = False
    elif endpoint.transport == "blaze" or endpoint.module == "fesl":
        name = "BLAZE_REDIRECTOR" if endpoint.transport == "blaze" else "FESL"
        if name == "FESL" and not TypeAdapter(bool).validate_python(
            os.getenv("UNISPY_FESL_TLS", "off")
        ):
            return None
        cert, key = (
            os.getenv(f"UNISPY_{name}_TLS_{kind}_FILE", "") for kind in ("CERT", "KEY")
        )
        legacy = TypeAdapter(bool).validate_python(
            os.getenv(f"UNISPY_{name}_ALLOW_LEGACY", "0")
        )
    else:
        return None
    if not cert or not key:
        raise ValueError(f"TLS certificate and key required for {endpoint.module}")
    return TlsAcceptor(
        EdgeConfig.model_validate(
            {"default_identity": (cert, key), "allow_legacy": legacy}
        )
    )
