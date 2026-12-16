import os

from pydantic import TypeAdapter

from frontends.gamespy.library.abstractions.server_launcher import (
    ServiceBase,
    ServicesFactory,
)
from frontends.gamespy.library.network.http_handler import HttpService
from frontends.gamespy.protocols.web_services.applications.client import Client
from frontends.library.network.tls.acceptor import TlsAcceptor
from frontends.library.network.tls.config import TlsConfig


class Service(ServiceBase):
    def __init__(self) -> None:
        network = HttpService
        if TypeAdapter(bool).validate_python(
            os.getenv("UNISPY_WEBSERVICES_TLS", "off")
        ):

            class HttpsService(HttpService):
                tls = TlsAcceptor(
                    TlsConfig.from_files("WEBSERVICES", allow_legacy=True)
                )

            network = HttpsService
        super().__init__(
            config_name="WebServices", client_cls=Client, network_server_cls=network
        )


if __name__ == "__main__":
    from frontends.gamespy.library.extentions.debug_helper import DebugHelper

    web = Service()
    helper = DebugHelper("./frontends/", ServicesFactory([web]))
    helper.start()
