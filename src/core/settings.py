"""Load the JSON files available to this process without consulting its environment."""

import json
import re
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from . import CONFIG_DIR
from .listener import ServerConfig
from .module_settings import ProtocolSettings


class ModuleConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    servers: dict[str, ServerConfig] = Field(default_factory=dict)
    options: dict[str, dict[str, str | int | bool | None]] = Field(default_factory=dict)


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
    options: dict[str, str] = {}
    declared = set()
    grouped = {}
    if not directory.is_dir():
        raise FileNotFoundError(f"Missing configuration directory {directory}")
    defaults = directory / "defaults.json"
    if defaults.is_file():
        data = ModuleConfig.model_validate(
            json.loads(defaults.read_text(), object_pairs_hook=unique_fields)
        )
        for section, fields in data.options.items():
            for key, value in fields.items():
                if value is not None:
                    options[f"UNISPY_{section}_{key}".upper()] = (
                        str(int(value)) if isinstance(value, bool) else str(value)
                    )
    for path in sorted(directory.glob("*.json")) + sorted(
        directory.glob("private/*.json")
    ):
        if path == defaults:
            continue
        obj = json.loads(
            path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields
        )
        if not isinstance(obj, dict):
            raise ValueError(f"Expected a JSON object in {path}")
        name = str(path.relative_to(directory).with_suffix("")).replace("\\", "/")
        documents[name] = obj
        module = ModuleConfig.model_validate(
            {k: obj.pop(k) for k in ("servers", "options") if k in obj}
        )
        if name not in ("backend", "frontend", "logging", "unittest") and obj:
            raise ValueError(f"Unknown section in {path}")
        for service, server in module.servers.items():
            if service in servers:
                raise ValueError(f"Duplicate listener {service} in {path}")
            servers[service] = server
        owner = {"ea_matchbot": "ea", "gamespy_pcm": "gamespy", "relay": "common"}.get(
            path.stem, path.stem
        )
        for section, fields in module.options.items():
            for key, value in fields.items():
                if not all(
                    re.fullmatch(r"[a-z][a-z0-9_]*", part) for part in (section, key)
                ):
                    raise ValueError(f"Invalid option name in {path}")
                # Keep existing protocol option identifiers and parser conventions.
                prefix = (
                    "gamespy_chat"
                    if owner == "gamespy" and section == "chat"
                    else section
                )
                option = f"UNISPY_{prefix}_{key}".upper()
                if option in declared:
                    raise ValueError(f"Duplicate setting {section}.{key} in {path}")
                declared.add(option)
                if value is not None:
                    options[option] = (
                        str(int(value)) if isinstance(value, bool) else str(value)
                    )
                if owner in ProtocolSettings.model_fields:
                    grouped.setdefault(owner, {}).setdefault(section, {})[key] = (
                        options.get(option)
                    )
    if not documents:
        raise ValueError(f"No configuration in {directory}")
    if unknown := options.keys() - declared:
        raise ValueError(f"Undeclared defaults: {sorted(unknown)}")
    documents["_modules"] = ProtocolSettings.model_validate(grouped)
    return documents, servers, options


documents, listeners, runtime_options = load_directory(CONFIG_DIR)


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
