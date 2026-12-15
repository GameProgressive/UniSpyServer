"""Compare Pyright and Ruff Format against a clean base checkout."""

import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path.cwd()


def run(*args: str, root: Path = ROOT) -> str:
    return subprocess.check_output(args, cwd=root, text=True)


def diagnostics(root: Path):
    result = subprocess.run(
        ["pyright", "--pythonpath", sys.executable, "--outputjson"],
        cwd=root,
        stdout=subprocess.PIPE,
        text=True,
    )
    if result.returncode not in (0, 1):
        raise RuntimeError("Pyright could not analyze the project")
    output = json.loads(result.stdout)
    if not output["summary"]["filesAnalyzed"]:
        raise RuntimeError("No Python files analyzed")
    for item in output["generalDiagnostics"]:
        if item["severity"] != "error":
            continue
        file = Path(item["file"])
        line = item["range"]["start"]["line"]
        source = file.read_text(encoding="utf-8").splitlines()
        message = item["message"].replace(str(root), ".")
        # Pyright expands an unspecialized generic after its base moves.
        # Match only unchanged declarations with the same override diagnostic.
        # Concrete type arguments and the number of errors still matter.
        if item.get("rule") == "reportIncompatibleVariableOverride":
            message = re.sub(r"\[Unknown(?:, Unknown)*\]", "", message)
        key = (
            str(file.relative_to(root)),
            item.get("rule"),
            message,
            source[line].strip() if line < len(source) else "",
        )
        yield key, line + 1


def unformatted(root: Path):
    paths = [name for name in ("src", "scripts/ci") if (root / name).is_dir()]
    result = subprocess.run(
        ["ruff", "format", "--check", "--output-format", "json", *paths],
        cwd=root,
        text=True,
        stdout=subprocess.PIPE,
    )
    if result.returncode not in (0, 1):
        raise RuntimeError("Ruff Format failed")
    return {
        str(Path(item["filename"]).relative_to(root))
        for item in json.loads(result.stdout)
    }


def check(base: Path):
    previous = Counter(key for key, _ in diagnostics(base))
    total = previous.total()
    errors = []
    for key, line in diagnostics(ROOT):
        if previous[key]:
            previous[key] -= 1
        else:
            errors.append(f"{key[0]}:{line} {key[1]} {key[2]}")
    formatting = unformatted(ROOT) - unformatted(base)
    for error in errors:
        print(error)
    for file in sorted(formatting):
        print(f"Run ruff format on {file}")
    message = f"Pyright baseline: {total} errors. New errors: {len(errors)}. Newly unformatted files: {len(formatting)}."
    print(message)
    if "GITHUB_STEP_SUMMARY" in os.environ:
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
            print(message, file=summary)
    return int(bool(errors or formatting))


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        base = Path(tmp).resolve()
        for name in ("src", "scripts/ci"):
            if run("git", "ls-tree", "--name-only", sys.argv[1], "--", name).strip():
                archive = base / "files.tar"
                run("git", "archive", "-o", str(archive), sys.argv[1], name)
                run("tar", "-xf", str(archive), root=base)
        (base / "pyrightconfig.json").write_bytes(
            Path("pyrightconfig.json").read_bytes()
        )
        raise SystemExit(check(base))
