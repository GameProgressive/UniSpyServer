import base64
import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict


class Prepared(BaseModel):
    model_config = ConfigDict(ser_json_bytes="base64")
    titles: list[dict]
    resources: list[dict]


def prepare(path: Path) -> Prepared:
    with path.open("rb") as stream:
        raw = stream.read(16 * 1024**2 + 1)
    return prepare_bytes(raw)


def prepare_bytes(raw: bytes) -> Prepared:
    if len(raw) > 16 * 1024**2:
        raise ValueError("Catalogue too large")
    data = json.loads(raw)
    if not isinstance(data, dict) or set(data) - {"titles", "resources"}:
        raise ValueError("Invalid catalogue")
    for entry in data.get("resources", []):
        if (entry.get("body") is None) == (entry.get("body_base64") is None):
            raise ValueError("Supply one resource body")
        value = entry.pop("body", None)
        encoded = entry.pop("body_base64", None)
        entry["content"] = (
            value.encode()
            if value is not None
            else base64.b64decode(encoded, validate=True)
        )
    return Prepared(titles=data.get("titles", []), resources=data.get("resources", []))
