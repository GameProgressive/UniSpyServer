"""Enforce UniSpy runtime package boundaries, including function-local imports."""

import ast
import re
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


_QUERY = re.compile(
    r"^\s*(?:SELECT\s+|INSERT\s+INTO\s+|UPDATE\s+\S+\s+SET\s+|DELETE\s+FROM\s+|WITH\s+\w+\s+AS\s*\()",
    re.IGNORECASE,
)


def native_query(node: ast.AST) -> bool:
    if not isinstance(node, ast.Call) or not node.args:
        return False
    name = (
        node.func.attr
        if isinstance(node.func, ast.Attribute)
        else getattr(node.func, "id", "")
    )
    if name not in {
        "execute",
        "executemany",
        "exec_driver_sql",
        "scalar",
        "scalars",
        "text",
        "SQL",
    }:
        return False
    value = node.args[0]
    if isinstance(value, ast.JoinedStr) and value.values:
        value = value.values[0]
    return (
        isinstance(value, ast.Constant)
        and isinstance(value.value, str)
        and bool(_QUERY.match(value.value))
    )


def violations():
    for layer, forbidden in FORBIDDEN.items():
        for path in sorted((SRC / layer).rglob("*.py")):
            for node in ast.walk(ast.parse(path.read_bytes())):
                if (
                    layer == "backends"
                    and path.name in {"data.py", "tickets.py"}
                    and isinstance(node, ast.Call)
                ):
                    name = (
                        node.func.attr
                        if isinstance(node.func, ast.Attribute)
                        else getattr(node.func, "id", "")
                    )
                    if name in {"Session", "get_engine", "commit", "rollback"}:
                        yield f"{path}:{node.lineno} receive the session from the handler and leave transaction control to it"
                if (
                    layer == "backends"
                    and isinstance(node, ast.Call)
                    and native_query(node)
                ):
                    yield f"{path}:{node.lineno} use SQLAlchemy ORM expressions for database queries"
                if (
                    isinstance(node, ast.Attribute)
                    and node.attr in {"environ", "getenv", "environb", "getenvb"}
                ) or (
                    isinstance(node, ast.ImportFrom)
                    and node.module == "os"
                    and any(
                        a.name in {"getenv", "environ", "getenvb", "environb"}
                        for a in node.names
                    )
                ):
                    yield f"{path}:{node.lineno} read application settings from JSON"
            if path.is_relative_to(SRC / layer / "tests"):
                blocked = forbidden | {"tests"}
                if layer == "frontends":
                    blocked |= {"sqlalchemy", "psycopg", "fastapi"}
                for node in ast.walk(ast.parse(path.read_bytes())):
                    for module in imports(node):
                        root = module.removeprefix("src.").split(".")[0]
                        if root in blocked:
                            yield f"{path}:{getattr(node, 'lineno', 0)} {layer} tests cannot import {module}"
                continue
            if "tests" in path.parts or "__pycache__" in path.parts:
                continue
            tree = ast.parse(path.read_bytes(), filename=str(path))
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.ImportFrom)
                    and node.module
                    and (
                        node.module == "core.contracts.base"
                        or (
                            path.name == "requests.py"
                            and layer == "backends"
                            and node.module.startswith("core.")
                        )
                    )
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
                            and alias.asname != "fnt"
                            and not (alias.asname or "").startswith("fnt_")
                        ):
                            yield f"{path}:{node.lineno} use fnt for request modules"
                for module in imports(node):
                    name = module.removeprefix("src.").split(".")[0]
                    if path.parent in (
                        SRC / "frontends/library/network/relay",
                        SRC / "frontends/library/network/quic",
                    ) and module.removeprefix("src.").startswith("core.contracts."):
                        yield f"{path} shared relay transport cannot depend on protocol contracts"
                    # Private credentials stay on the host. Only pure frontend
                    # checks may be called directly from backend protocol handlers.
                    verification = path.is_relative_to(
                        SRC / "backends/protocols"
                    ) and module in {
                        "frontends.verification",
                        "frontends.verification.atlas",
                        "frontends.verification.certificate",
                    }
                    if name in forbidden and not verification:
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


def frontend_violations():
    root = SRC / "frontends"
    for filename in ("server_launcher.py", "listener.py"):
        for path in root.rglob(filename):
            for cls in ast.walk(ast.parse(path.read_bytes())):
                if not isinstance(cls, ast.ClassDef):
                    continue
                for node in cls.body:
                    if isinstance(node, ast.Assign):
                        targets = node.targets
                    elif isinstance(node, ast.AnnAssign):
                        targets = [node.target]
                    else:
                        continue
                    for target in targets:
                        if isinstance(target, ast.Name) and target.id in {
                            "protocol_client",
                            "listeners",
                        }:
                            yield f"{path}:{node.lineno} use constructor bindings instead of {target.id}"
    for path in (root / "runtime").rglob("*.py"):
        yield f"{path} keep transport in library and service wiring in protocol launchers"
    for legacy in ("gateway", "publishers", "ssl_edge"):
        if any((root / legacy).rglob("*.py")):
            yield f"{legacy} must not own protocol implementations"
    reference = root / "gamespy/protocols/presence_search_player"
    required = {
        f.relative_to(reference)
        for f in reference.glob("*/*.py")
        if f.name != "directory.py"
    }
    if len(required) < 11:
        yield "Incomplete Presence Search Player reference layout"
    # Versioned protocols share their top-level launcher.
    services = set(root.glob("*/protocols/*/applications"))
    for backend in (SRC / "backends/protocols").glob("*/*/requests.py"):
        family, module = backend.parts[-3:-1]
        services.add(root / family / "protocols" / module / "applications")
    for sub in (
        "query_report/v?",
        "server_browser/v?",
        "web_services/modules/*",
    ):
        services.update(
            p / "applications"
            for p in (root / "gamespy/protocols").glob(sub)
            if p.is_dir() and not p.name.startswith("_")
        )
    services.add(root / "relay/applications")
    for apps in sorted(services):
        service = apps.parent
        if service.name in {"server_browser", "query_report"}:
            for version in ("v1", "v2"):
                if not (service / version).is_dir():
                    yield f"{service} missing {version}"
            continue
        for name in required | {Path("__init__.py")}:
            path = service / name
            if not path.is_file():
                yield f"{path} missing frontend layer"
            elif name.name != "__init__.py":
                tree = ast.parse(path.read_bytes())
                if not any(not isinstance(n, ast.Expr) for n in tree.body):
                    yield f"{path} empty frontend layer"
                if name == Path("applications/client.py"):
                    for cls in tree.body:
                        if (
                            isinstance(cls, ast.ClassDef)
                            and cls.name == "Client"
                            and not cls.bases
                        ):
                            yield f"{path} use a concrete client derived from ClientBase"
                if any(
                    isinstance(n, ast.ClassDef) and n.name == "FrameHandler"
                    for n in ast.walk(tree)
                ):
                    yield f"{path} use command handlers"
    for path in root.rglob("applications/*.py"):
        if path.name == "handlers.py" or "tests" in path.parts:
            continue
        for node in ast.walk(ast.parse(path.read_bytes())):
            if isinstance(node, ast.ClassDef) and (
                node.name.endswith("Handler")
                or any(
                    ast.unparse(base).endswith(
                        (
                            "HandlerBase",
                            "LocalHandler",
                            "PacketHandler",
                            "OperationHandler",
                        )
                    )
                    for base in node.bases
                )
            ):
                yield f"{path}:{node.lineno} move {node.name} to applications/handlers.py"
    for path in root.glob("*/protocols/**/*.py"):
        if {"aggregation", "aggregations"}.intersection(path.parts) or (
            path.parent.name == "abstractions"
            and path.name in {"contract.py", "handlers.py"}
        ):
            yield f"{path} noncanonical protocol path"


if __name__ == "__main__":
    errors = [*violations(), *protocol_violations(), *frontend_violations()]
    if errors:
        raise SystemExit("\n".join(errors))
    print("Runtime package boundaries verified")
