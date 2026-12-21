"""Generate a version and stage only the files required to deploy prebuilt images."""

import json
import os
import re
import shutil
import sys
from pathlib import Path


def version() -> str:
    ref = os.environ["GITHUB_REF"]
    if ref.startswith("refs/tags/v"):
        value = ref.removeprefix("refs/tags/")
    else:
        source = Path("src/core/version.py")
        match = re.search(r'^VERSION = "([0-9.]+)"$', source.read_text(), re.M)
        if not match:
            raise ValueError("Missing application version")
        value = f"v{match[1]}-{os.environ['GITHUB_SHA'][:12]}"
    if not re.fullmatch(r"v[0-9][0-9A-Za-z_.-]{0,126}", value):
        raise ValueError("Version must be a Docker-compatible v tag")
    return value


def stage(dest: Path, tag: str):
    dest.mkdir(parents=True)
    for name in (
        "docker/.env.example",
        "common/init.sql",
        "common/dns/dns.json",
    ):
        (dest / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(name, dest / name)
    for folder, pattern in (
        ("common/database", "*.sql"),
        ("docs", "*.md"),
        ("docker/compose", "*.yml"),
    ):
        for path in Path(folder).rglob(pattern):
            target = dest / path
            target.parent.mkdir(parents=True, exist_ok=True)
            text = path.read_text()
            if folder == "docker/compose":
                if path.name == "backend.yml":
                    text = text.replace(
                        "    build:\n      context: ../..\n      dockerfile: docker/Dockerfile\n      target: backend\n    pull_policy: build",
                        "    pull_policy: never",
                    )
                    if "    build:" in text or "pull_policy: build" in text:
                        raise ValueError("Unexpected backend build section")
                    text = text.replace(
                        "image: unispy-backend:local", f"image: unispy-backend:{tag}"
                    )
                elif path.parent.name == "frontends":
                    text = (
                        text.replace(
                            "    build:\n      context: ../../..\n      dockerfile: docker/Dockerfile\n      target: frontend\n",
                            "",
                        )
                        .replace(
                            "  build:\n    context: ../../..\n    dockerfile: docker/Dockerfile\n    target: frontend\n",
                            "",
                        )
                        .replace("pull_policy: build", "pull_policy: never")
                    )
                    text = text.replace(
                        "image: unispy-frontend:local", f"image: unispy-frontend:{tag}"
                    )
                if "unispy-python" in text:
                    raise ValueError(f"Unversioned image in {path}")
            target.write_text(text)
    (dest / "common/config").mkdir()
    for name in (
        "gamespy",
        "relay",
        "electronic_arts",
        "sony_computer_entertainment",
        "bioware",
        "activision",
        "team17",
        "common",
        "nintendo_wifi_connection",
        "frontend",
        "logging",
        "unittest",
    ):
        path = Path("common/config") / (name + ".json")
        if "options" in json.loads(path.read_text()):
            raise ValueError(f"Upgrade legacy options before packaging {path}")
        shutil.copyfile(path, dest / path)
    cfg = json.loads(Path("common/backend.example.json").read_text())
    cfg.pop("mongodb", None)
    (dest / "src/core").mkdir(parents=True)
    for filename in ("__init__.py", "credentials.py"):
        shutil.copyfile(Path("src/core") / filename, dest / "src/core" / filename)
    cfg["postgresql"]["password"] = ""
    (dest / "common/backend.example.json").write_text(json.dumps(cfg, indent=2))
    shutil.copyfile("docker/configure.py", dest / "configure.py")
    (dest / "README.md").write_text(
        Path("docker/OFFLINE.md").read_text().replace("{{VERSION}}", tag)
    )
    (dest / "VERSION").write_text(tag + "\n" + os.environ["GITHUB_SHA"] + "\n")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(version())
    else:
        stage(Path(sys.argv[1]), version())
