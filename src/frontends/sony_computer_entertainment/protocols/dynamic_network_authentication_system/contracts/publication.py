import re
from pathlib import Path

from core.contracts.publication import DnasCatalog


def _read(path: Path, minimum: int = 1) -> bytes:
    if not path.is_file() or path.is_symlink():
        raise ValueError(f"Expected a file: {path}")
    with path.open("rb") as source:
        value = source.read(1024**2 + 1)
    if not minimum <= len(value) <= 1024**2:
        raise ValueError(f"Unexpected response length: {path}")
    return value


def prepare(root: Path) -> DnasCatalog:
    error = _read(root / "error-response.bin")
    total = len(error)
    entries = []
    for region in ("eu", "us", "gai"):
        for endpoint in ("others", "connect"):
            directory = root / region / endpoint
            if directory.is_symlink() or directory.parent.is_symlink():
                raise ValueError("Symlink in catalog")
            if not directory.exists():
                continue
            for file in directory.iterdir():
                match = re.fullmatch(r"([0-9a-f]{16})_([0-9a-f]{8})\.bin", file.name)
                if not match:
                    raise ValueError(f"Unexpected catalog entry: {file}")
                body = _read(file, 0x148 if endpoint == "connect" else 1)
                total += len(body)
                if len(entries) >= 4096 or total > 64 * 1024**2:
                    raise ValueError("Catalog too large")
                entries.append(
                    {
                        "region": region,
                        "endpoint": endpoint,
                        "title": bytes.fromhex(match[1]),
                        "kind": bytes.fromhex(match[2]),
                        "body": body,
                    }
                )
    return DnasCatalog(error=error, entries=entries)
