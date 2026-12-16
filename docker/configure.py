"""Create private credentials once in an extracted offline deployment."""

import json
import os
import secrets
from pathlib import Path

root = Path(__file__).resolve().parent
config = root / "common/config.json"
env = root / "docker/compose/.env"
if config.exists() or env.exists():
    raise SystemExit("Refusing to replace existing config.json or .env")
os.umask(0o077)
data = json.loads((root / "common/config.example.json").read_text())
data["backend"]["token_secret_key"] = secrets.token_hex(32)
values = []
for section, variable in [("postgresql", "POSTGRES"), ("redis", "REDIS")]:
    password = secrets.token_hex(24)
    data[section]["password"] = password
    values.append(f"UNISPY_{variable}_PASSWORD={password}")
with config.open("x") as output:
    json.dump(data, output, indent=2)
with env.open("x") as output:
    output.write("\n".join(values) + "\n")
