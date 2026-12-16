from __future__ import annotations

from typing import TYPE_CHECKING

from .config import EdgeConfig

if TYPE_CHECKING:
    from .legacy import Identity
    from .legacy_hello import ClientHello


class ConsoleCertificates:
    def __init__(self, config: EdgeConfig):
        from .legacy import Identity

        assert config.default_identity
        self.default = Identity.load(*config.default_identity)
        self.by_host = {
            name: Identity.load(*files) for name, files in config.host_certs.items()
        }
        self.record = (
            Identity.load(*config.tls_record_identity)
            if config.tls_record_identity
            else self.default
        )
        self.by_path: dict[str, Identity] = {}
        if config.nds_identity:
            self.by_path["ntr_nitro"] = self.by_path["twl_dsi"] = Identity.load(
                *config.nds_identity
            )
        for path, files in (
            ("sce_dnas", config.sce_dnas_identity),
            ("gamespy_sdk", config.gamespy_identity),
        ):
            self.by_path[path] = Identity.load(*files) if files else self.default

    def select(self, hello: ClientHello) -> Identity:
        if hello.path in self.by_path:
            return self.by_path[hello.path]
        fallback = self.record if hello.framing == "tls_record" else self.default
        return self.by_host.get(hello.sni or "", fallback)
