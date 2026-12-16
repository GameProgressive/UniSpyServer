"""Check static imports against service boundaries without importing application code."""

import ast
from importlib.util import resolve_name
from pathlib import Path

SRC = Path("src")


def boundary(package: str) -> str:
    parts = package.split(".")
    if parts[0] not in {"core", "backends", "frontends", "tests"}:
        return ""
    if "tests" in parts:
        return package
    if "protocols" in parts and len(parts) > 4:
        if parts[4] == "modules":
            return ".".join(parts[:6])
        if parts[4] in {"v1", "v2"}:
            return ".".join(parts[:5])
    if "protocols" in parts:
        return ".".join(parts[:4])
    if parts[:2] == ["core", "contracts"] or parts[:2] == ["backends", "routers"]:
        return ".".join(parts[:3])
    if parts[0] == "frontends" and len(parts) > 2 and parts[2] == "library":
        return ".".join(parts[:3])
    if parts[:2] in (["frontends", "library"], ["backends", "library"]):
        return ".".join(parts[:2])
    return package


def internal(package: str, target: str) -> bool:
    # A module file belongs to its containing package. A directory is itself a package.
    path = SRC.joinpath(*target.split("."))
    other = target.rpartition(".")[0] if path.with_suffix(".py").is_file() else target
    return boundary(package) == boundary(other)


def violations(path: Path, tree: ast.AST):
    package = ".".join(path.parent.relative_to(SRC).parts)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            target = resolve_name("." * node.level + (node.module or ""), package)
            if internal(package, target) != bool(node.level):
                yield node, target
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if internal(package, alias.name):
                    yield node, alias.name


if __name__ == "__main__":
    errors = []
    for path in SRC.rglob("*.py"):
        for node, target in violations(path, ast.parse(path.read_bytes())):
            errors.append(
                f"{path}:{node.lineno} use {'relative' if internal('.'.join(path.parent.relative_to(SRC).parts), target) else 'absolute'} import for {target}"
            )
    if errors:
        raise SystemExit("\n".join(errors))
