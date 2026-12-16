"""Initialize a source or offline deployment, or add missing signing keys."""

import argparse
import json
import os
import secrets
from pathlib import Path
from tempfile import NamedTemporaryFile


def configure(root: Path, upgrade: bool) -> None:
    config = root / "common/config/backend.json"
    env = root / "docker/compose/.env"
    bfmc = config.with_name("bfmc.json")
    os.umask(0o077)
    if upgrade:
        data = json.loads(config.read_text(encoding="utf-8"))
        changed = data.pop("redis", None) is not None
        relay = data.setdefault("options", {}).setdefault("relay", {})
        if not relay.get("signing_key"):
            relay["signing_key"] = secrets.token_hex(32)
            changed = True
        if changed:
            with NamedTemporaryFile(
                mode="w", dir=config.parent, delete=False
            ) as output:
                json.dump(data, output, indent=2)
            os.replace(output.name, config)
        if env.exists():
            lines = env.read_text().splitlines(keepends=True)
            kept = [
                line for line in lines if not line.lstrip().startswith("UNISPY_REDIS_")
            ]
            if lines != kept:
                with NamedTemporaryFile(
                    mode="w", dir=env.parent, delete=False
                ) as output:
                    output.writelines(kept)
                os.replace(output.name, env)
    else:
        if config.exists() or env.exists() or bfmc.exists():
            raise SystemExit(
                "Refusing to replace existing backend.json, bfmc.json or .env"
            )
        data = json.loads((root / "common/backend.example.json").read_text())
        data["token_secret_key"] = secrets.token_hex(32)
        data["options"]["relay"]["signing_key"] = secrets.token_hex(32)
        password = secrets.token_hex(24)
        data["postgresql"]["password"] = password
        with config.open("x") as output:
            json.dump(data, output, indent=2)
        with env.open("x") as output:
            output.write(f"UNISPY_POSTGRES_PASSWORD={password}\n")
    if not bfmc.exists():
        with bfmc.open("x") as output:
            json.dump(
                {"options": {"bfmc": {"signing_key": secrets.token_hex(32)}}},
                output,
                indent=2,
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--upgrade",
        action="store_true",
        help="Remove obsolete cache settings and add missing signing keys",
    )
    root = Path(__file__).resolve().parent
    if not (root / "common").is_dir():
        root = root.parent
    configure(root, parser.parse_args().upgrade)
