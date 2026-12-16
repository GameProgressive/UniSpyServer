"""Resolve only trusted listener definitions, never client-provided module paths."""

from functools import cache
from importlib import import_module

from core.contracts.listeners import ENDPOINTS


@cache
def service_type(name):
    spec = ENDPOINTS[name]
    package = f"frontends.{spec.family}.protocols.{spec.module}.applications"
    return import_module(package + ".server_launcher").Service
