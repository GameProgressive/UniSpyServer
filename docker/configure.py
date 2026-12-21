"""Install local credentials and migrate legacy JSON without loading application code."""

import argparse
import json
import os
import secrets
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

HERE = Path(__file__).resolve().parent
ROOT = HERE if (HERE / "common").is_dir() else HERE.parent
sys.path.insert(0, str(ROOT / "src"))
from core.credentials import CREDENTIALS


def write(path: Path, text: str, private: bool = True) -> None:
    if path.exists() and path.read_text() == text:
        if private:
            path.chmod(0o600)
        return
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as output:
        output.write(text)
    if not private:
        os.chmod(output.name, path.stat().st_mode & 0o777 if path.exists() else 0o644)
    os.replace(output.name, path)


def configure(root: Path, upgrade: bool) -> None:
    common = root / "common"
    directory = common / "config"
    credentials = common / "credentials"
    env = root / "docker/compose/.env"
    backend = directory / "backend.json"
    if not upgrade and any(
        p.exists()
        for p in (backend, env, directory / "private", directory / "bfmc.json")
    ):
        raise SystemExit("Existing deployment detected. Use --upgrade.")
    data = json.loads(
        (backend if upgrade else common / "backend.example.json").read_text()
    )
    for key in ("redis", "token_secret_key", "token_algorithm", "token_expire_time"):
        data.pop(key, None)
    for key in ("trust_server_cert", "ssl_key", "ssl_password", "root_cert"):
        data["postgresql"].pop(key, None)
    if not upgrade:
        data["postgresql"]["password"] = secrets.token_hex(24)

    targets = {
        (section, field): credentials / service / f"{section}.{field}"
        for service, fields in CREDENTIALS.items()
        for section, field in fields
    }
    pending = {}
    changes = {}
    backups = {}
    for path in sorted(directory.rglob("*.json")):
        obj = data if path == backend else json.loads(path.read_text())
        if "options" not in obj:
            continue
        options = obj.pop("options")
        for section, fields in options.items():
            for field, value in fields.items():
                target = targets.get((section, field))
                if target is None or value in (None, ""):
                    continue
                old = pending.get(target)
                if target.is_file():
                    old = target.read_text().rstrip("\r\n")
                if old and old != str(value):
                    raise SystemExit(
                        f"Conflicting {section}.{field}. Resolve before upgrade."
                    )
                pending[target] = str(value)
        backup = common / "legacy-settings" / path.relative_to(directory)
        if backup.exists() and backup.read_bytes() != path.read_bytes():
            raise SystemExit(
                f"Existing backup differs at {backup}. Preserve both before retrying."
            )
        backups[backup] = path.read_text()
        changes[path] = obj
    for key in (
        ("relay", "signing_key"),
        ("bfmc", "signing_key"),
        ("urs", "api_token"),
    ):
        target = targets[key]
        if target not in pending and not target.exists():
            pending[target] = secrets.token_hex(32)

    credentials.mkdir(mode=0o700, exist_ok=True)
    credentials.chmod(0o700)
    (credentials / "player").mkdir(mode=0o700, exist_ok=True)
    for service in CREDENTIALS:
        (credentials / service).mkdir(mode=0o700, exist_ok=True)
    for path, text in {**backups, **pending}.items():
        write(path, text)
    for path, obj in changes.items():
        if path == backend:
            continue
        if not obj or obj == {"servers": {}}:
            path.unlink()
        else:
            write(path, json.dumps(obj, indent=2) + "\n", path.parent != directory)
    if backups:
        print(
            "Old options archived in common/legacy-settings. Review custom values before restarting. Only credentials are migrated automatically."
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upgrade", action="store_true")
    configure(ROOT, parser.parse_args().upgrade)
