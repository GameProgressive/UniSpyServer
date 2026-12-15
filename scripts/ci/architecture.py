"""Enforce UniSpy runtime package boundaries, including function-local imports."""

import ast
from pathlib import Path

SRC = Path("src")
FORBIDDEN = {
    "core": {"frontends", "backends"},
    "frontends": {"backends"},
    "backends": {"frontends"},
}


def imports(node: ast.AST):
    if isinstance(node, ast.Import):
        yield from (alias.name for alias in node.names)
    elif isinstance(node, ast.ImportFrom):
        if node.module:
            yield node.module
            if node.module == "src":
                yield from (alias.name for alias in node.names)
    elif isinstance(node, ast.Call) and node.args:
        target = node.func
        if (
            isinstance(target, ast.Name)
            and target.id in ("__import__", "import_module")
        ) or (isinstance(target, ast.Attribute) and target.attr == "import_module"):
            arg = node.args[0]
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                yield arg.value


def violations():
    for layer, forbidden in FORBIDDEN.items():
        for path in sorted((SRC / layer).rglob("*.py")):
            # Integration tests deliberately exercise both services.
            if "tests" in path.parts or "__pycache__" in path.parts:
                continue
            tree = ast.parse(path.read_bytes(), filename=str(path))
            for node in ast.walk(tree):
                for module in imports(node):
                    name = module.removeprefix("src.").split(".")[0]
                    if name in forbidden:
                        yield f"{path}:{getattr(node, 'lineno', 0)} imports {module}"
                    if (
                        path.is_relative_to(SRC / "frontends" / "library")
                        and name == "frontends"
                        and module.removeprefix("src.").split(".")[1:2] != ["library"]
                    ):
                        line = getattr(node, "lineno", 0)
                        yield f"{path}:{line} shared networking imports {module}"
                if (
                    layer == "core"
                    and isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and node.name == "gs_parse"
                ):
                    yield f"{path}:{node.lineno} GameSpy parsing belongs in frontends"


if __name__ == "__main__":
    errors = list(violations())
    if errors:
        raise SystemExit("\n".join(errors))
    print("Runtime package boundaries verified")
