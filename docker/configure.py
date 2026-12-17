"""Initialize deployment files or migrate an existing configuration by module."""

import argparse
import json
import os
import secrets
from pathlib import Path
from tempfile import NamedTemporaryFile


def write(path: Path, text: str, private: bool = True) -> None:
    if path.exists() and path.read_text() == text:
        if private:
            path.chmod(0o600)
        return
    with NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as output:
        output.write(text)
    if not private:
        os.chmod(output.name, path.stat().st_mode & 0o777 if path.exists() else 0o644)
    os.replace(output.name, path)


def configure(root: Path, upgrade: bool) -> None:
    directory = root / "common/config"
    env = root / "docker/compose/.env"
    private = directory / "private"
    backend = directory / "backend.json"
    if not upgrade and any(
        p.exists() for p in (backend, env, private, directory / "bfmc.json")
    ):
        raise SystemExit("Existing deployment detected. Use --upgrade.")
    data = json.loads(
        (backend if upgrade else root / "common/backend.example.json").read_text()
    )
    for key in ("redis", "token_secret_key", "token_algorithm", "token_expire_time"):
        data.pop(key, None)
    for key in ("trust_server_cert", "ssl_key", "ssl_password", "root_cert"):
        data["postgresql"].pop(key, None)
    if not upgrade:
        data["postgresql"]["password"] = secrets.token_hex(24)

    def load(name):
        path = directory / (name + ".json")
        return json.loads(path.read_text()) if path.exists() else {}

    files = {
        name: load(name) for name in ("common", "gamespy", "ea", "logging", "unittest")
    }
    destinations = {}
    for template in sorted((root / "common/private.example").glob("*.json")):
        name = "private/" + template.stem
        files[name] = load(name)
        for section, fields in json.loads(template.read_text())["options"].items():
            target = files[name].setdefault("options", {}).setdefault(section, {})
            for key, default in fields.items():
                target.setdefault(key, default)
                destinations[section, key] = name

    def move(name, section, key, value):
        name = destinations.get((section, key), name)
        target = files[name].setdefault("options", {}).setdefault(section, {})
        old = target.get(key)
        if old not in (None, "") and value not in (None, "", old):
            raise SystemExit(
                f"Conflicting {section}.{key} in {name}. Resolve before upgrade."
            )
        if old in (None, ""):
            target[key] = value

    logging = files["logging"]
    if "unittest" in logging:
        files["unittest"]["unittest"] = logging.pop("unittest")
    files["unittest"].setdefault("options", {}).setdefault("test", {})
    legacy = ("bfmc", "relay", "ssl_edge", "public_api")
    for source in legacy:
        obj = load(source)
        if obj.get("servers") or obj.keys() - {"servers", "options"}:
            raise SystemExit(f"Unexpected sections in {source}.json")
        for section, fields in obj.get("options", {}).items():
            for key, value in fields.items():
                if source == "bfmc" and (section, key) not in destinations:
                    raise SystemExit(f"Unknown BFMC setting {key}")
                move("common", section, key, value)
    for name in ("gamespy", "common", "ea"):
        options = files[name].setdefault("options", {})
        for key, value in options.pop("gamespy_chat", {}).items():
            move("gamespy", "chat", key, value)
        for section, key in destinations:
            if key in options.get(section, {}):
                move(name, section, key, options[section].pop(key))
    for section, fields in data.pop("options", {}).items():
        for key, value in fields.items():
            target = {"test": "unittest", "chat": "gamespy"}.get(section)
            if not target and (section, key) not in destinations:
                raise SystemExit(f"Unknown backend setting {section}.{key}")
            move(target, section, key, value)
    for section in ("relay", "bfmc"):
        target = files[destinations[section, "signing_key"]]["options"][section]
        if not target["signing_key"]:
            target["signing_key"] = secrets.token_hex(32)

    private.mkdir(mode=0o700, exist_ok=True)
    private.chmod(0o700)
    # Persist secrets before removing them from any previous location.
    for name in sorted(files, key=lambda name: not name.startswith("private/")):
        path = directory / (name + ".json")
        if files[name] != load(name) or name.startswith("private/"):
            write(
                path,
                json.dumps(files[name], indent=2) + "\n",
                name.startswith("private/"),
            )
    write(backend, json.dumps(data, indent=2) + "\n")
    if not upgrade:
        write(env, f"UNISPY_POSTGRES_PASSWORD={data['postgresql']['password']}\n")
    elif env.exists():
        write(
            env,
            "".join(
                line
                for line in env.read_text().splitlines(True)
                if not line.lstrip().startswith("UNISPY_REDIS_")
            ),
        )
    for name in legacy:
        (directory / (name + ".json")).unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--upgrade", action="store_true", help="Migrate existing settings"
    )
    root = Path(__file__).resolve().parent
    if not (root / "common").is_dir():
        root = root.parent
    configure(root, parser.parse_args().upgrade)
