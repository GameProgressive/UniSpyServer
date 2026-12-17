"""Load listener and process configuration. Protocol behavior lives in Python."""

import json
from pathlib import Path

from . import CONFIG_DIR
from .credentials import read_credentials
from .deployments import DEPLOYMENT, DEPLOYMENTS
from .listener import ServerConfig
from .module_settings import ProtocolSettings


def unique_fields(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError(f"Duplicate configuration field {key}")
        fields[key] = value
    return fields


def load_directory(directory: Path):
    documents = {}
    servers = {}
    if not directory.is_dir():
        raise FileNotFoundError(f"Missing configuration directory {directory}")
    for path in sorted(directory.glob("*.json")):
        obj = json.loads(
            path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields
        )
        if not isinstance(obj, dict):
            raise ValueError(f"Expected a JSON object in {path}")
        if "options" in obj:
            raise ValueError(f"Legacy options in {path}. Run configure.py --upgrade")
        for service, data in obj.pop("servers", {}).items():
            if service in servers:
                raise ValueError(f"Duplicate listener {service} in {path}")
            servers[service] = ServerConfig.model_validate(data)
        if path.stem not in ("backend", "frontend", "logging", "unittest") and obj:
            raise ValueError(f"Unknown section in {path}")
        documents[path.stem] = obj
    if not documents:
        raise ValueError(f"No configuration in {directory}")
    return documents, servers


def protocol_defaults(deployment: str | None, credentials: Path):
    """Expose typed defaults and the string view used by protocol parsers."""
    profile = DEPLOYMENTS[deployment] if deployment else {}
    values = read_credentials(credentials)
    modules = ProtocolSettings()
    for _, module in modules:
        for section, settings in module:
            prefix = "gamespy_chat" if section == "chat" else section
            fields = dict(profile.get(section, {}))
            for key in type(settings).model_fields:
                name = f"UNISPY_{prefix}_{key}".upper()
                if name in values:
                    fields[key] = values[name]
            typed = type(settings).model_validate(fields)
            setattr(module, section, typed)
            for key, value in typed:
                if value is not None:
                    values[f"UNISPY_{prefix}_{key}".upper()] = (
                        str(int(value)) if isinstance(value, bool) else str(value)
                    )
    for key, value in profile.get("gateway", {}).items():
        values[f"UNISPY_GATEWAY_{key}".upper()] = value
    return modules, values


documents, listeners = load_directory(CONFIG_DIR)
modules, runtime_options = protocol_defaults(
    DEPLOYMENT, CONFIG_DIR.parent / "credentials"
)


def signing_key(service: str) -> bytes:
    """Keep event signatures independent of relay path grants."""
    value = runtime_options.get(f"UNISPY_{service}_SIGNING_KEY", "")
    if (
        len(value) < 32
        or not value.isascii()
        or not value.isprintable()
        or " " in value
    ):
        raise ValueError(
            f"Configure {service} signing_key with at least 32 printable non-space ASCII characters"
        )
    return value.encode("ascii")
