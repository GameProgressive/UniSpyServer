"""Create private credentials once for source or offline deployment."""

import json
import os
import secrets
from pathlib import Path

root = Path(__file__).resolve().parent
if not (root / "common").is_dir():
    root = root.parent
config = root / "common/config/backend.json"
env = root / "docker/compose/.env"
if config.exists() or env.exists():
    raise SystemExit("Refusing to replace existing backend.json or .env")
os.umask(0o077)
data = json.loads((root / "common/backend.example.json").read_text())
data["token_secret_key"] = secrets.token_hex(32)
values = []
for section, variable in [("postgresql", "POSTGRES"), ("redis", "REDIS")]:
    password = secrets.token_hex(24)
    data[section]["password"] = password
    values.append(f"UNISPY_{variable}_PASSWORD={password}")
with config.open("x") as output:
    json.dump(data, output, indent=2)
with env.open("x") as output:
    output.write("\n".join(values) + "\n")
