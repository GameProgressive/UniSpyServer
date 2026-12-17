from importlib import import_module

from frontends.library.abstractions.server_launcher import ServiceBase


def client_type(service: type[ServiceBase]):
    package = service.__module__.rsplit(".", 1)[0]
    return import_module(f"{package}.client").Client
