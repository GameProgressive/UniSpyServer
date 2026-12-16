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
                if isinstance(node, ast.ImportFrom) and node.module:
                    if node.module == "core.contracts.base" or (
                        path.name == "requests.py"
                        and layer == "backends"
                        and node.module.startswith("core.")
                    ):
                        yield f"{path}:{node.lineno} import the contract module with an alias"
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if (
                            alias.name == "core.contracts.base"
                            and alias.asname != "core"
                        ):
                            yield f"{path}:{node.lineno} use core for the base contract"
                        if (
                            layer != "core"
                            and alias.name.startswith("core.contracts.")
                            and alias.name.endswith((".requests", "_requests"))
                        ):
                            if alias.asname != "fnt" and not (
                                alias.asname or ""
                            ).startswith("fnt_"):
                                yield f"{path}:{node.lineno} use fnt for request modules"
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


def protocol_violations():
    root = SRC / "backends" / "protocols"
    required = {"requests.py", "handlers.py", "responses.py", "data.py"}
    services = {p.parent for p in root.rglob("*.py") if p.name in required}
    for service in sorted(services):
        for name in sorted(required):
            path = service / name
            if not path.is_file():
                yield f"{path} missing protocol layer"
                continue
            module = ast.parse(path.read_bytes(), filename=str(path))
            definitions = [
                n for n in module.body if isinstance(n, (ast.ClassDef, ast.FunctionDef))
            ]
            if not definitions:
                yield f"{path} needs a local implementation"
            if name == "handlers.py":
                handlers = [
                    n
                    for n in definitions
                    if isinstance(n, ast.ClassDef)
                    and any(
                        ast.unparse(base).split("[")[0] == "HandlerBase"
                        for base in n.bases
                    )
                ]
                if not handlers:
                    yield f"{path} needs a HandlerBase implementation"
                for handler in handlers:
                    if not any(
                        isinstance(base, ast.Subscript) for base in handler.bases
                    ):
                        continue
                    fields = {
                        ast.unparse(n.target)
                        for n in handler.body
                        if isinstance(n, ast.AnnAssign)
                    }
                    for field in sorted({"_request", "_result", "response"} - fields):
                        yield f"{path}:{handler.lineno} missing {field} annotation"
    for path in root.rglob("__init__.py"):
        for node in ast.parse(path.read_bytes()).body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                yield f"{path}:{node.lineno} move implementation out of package initializer"
    routers = SRC / "backends" / "routers"
    for path in [*routers.rglob("*.py"), *root.rglob("handlers.py")]:
        tree = ast.parse(path.read_bytes())
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not isinstance(
                node.func, ast.Attribute
            ):
                continue
            if node.func.attr in {
                "query",
                "execute",
                "scalar",
                "scalars",
                "add",
                "delete",
                "flush",
                "commit",
            } and ast.unparse(node.func.value) in {"db", "session", "self._session"}:
                yield f"{path}:{node.lineno} move storage calls to data.py"


if __name__ == "__main__":
    errors = [*violations(), *protocol_violations()]
    if errors:
        raise SystemExit("\n".join(errors))
    print("Runtime package boundaries verified")
