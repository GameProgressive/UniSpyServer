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

    # Inventory code paths that may depend on database identifiers.
    import re
    import subprocess
    pattern = re.compile(r'(?i)\b(emailverified|lastip|lastonline|createddate|userid|serverflag|statstring|profileid|uniquenick|namespaceid|partnerid|productid|gamename|cdkeyenc|authtoken|targetid|sender_profileid|receiver_profileid|gameid|secretkey|groupid|roomname|partnername|ptype|dindex|tableid|avaliable|from_user|to_user|messages|web_sessions|atlas_sessions|atlas_connections|from_subprofile_id|to_subprofile_id)\b')
    for item in subprocess.check_output(['git','ls-files','-s'],text=True).splitlines():
        path=Path(item.split('\t')[-1])
        if path.suffix in ('.py','.sql','.sh','.yml','.yaml') and (pattern.search(path.read_text(errors='ignore')) or 'pg_orm' in path.read_text(errors='ignore') or 'register.py'==path.name):
            print('SCHEMA_PATH',item.split()[0],path)

