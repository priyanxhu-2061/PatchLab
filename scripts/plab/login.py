"""Recognize the functions that reject visitors who are not logged in."""

import ast
from collections.abc import Iterator
from pathlib import Path

from plab.workspace import parse_project

FunctionNode = ast.FunctionDef | ast.AsyncFunctionDef

LOGIN_STATUSES = {401, 403}
LOGIN_STATUS_NAMES = {"HTTP_401_UNAUTHORIZED", "HTTP_403_FORBIDDEN"}


def find_login_functions(root: Path) -> set[str]:
    """Names of functions that reject visitors who are not logged in."""
    trees = [tree for _, tree in parse_project(root)]
    schemes = set().union(*map(security_schemes, trees))
    needs: dict[str, set[str]] = {}
    logins = set()
    for tree in trees:
        for function in functions_in(tree):
            dependencies = {parameter_dependency(a, d) for a, d in parameters_of(function)}
            needs.setdefault(function.name, set()).update(dependencies - {None})
            if dependencies & schemes or any(map(is_login_error, ast.walk(function))):
                logins.add(function.name)
    while more := {name for name, used in needs.items() if used & logins} - logins:
        logins |= more
    return logins


def security_schemes(tree: ast.Module) -> set[str]:
    """Variables such as scheme = OAuth2PasswordBearer(...)."""
    classes, modules = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("fastapi.security"):
            classes |= {alias.asname or alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module == "fastapi":
            modules |= {a.asname or a.name for a in node.names if a.name == "security"}
    schemes = set()
    for node in ast.walk(tree):
        if not (isinstance(node, (ast.Assign, ast.AnnAssign)) and isinstance(node.value, ast.Call)):
            continue
        made_by = node.value.func
        from_module = isinstance(made_by, ast.Attribute) and last_name(made_by.value) in modules
        if from_module or last_name(made_by) in classes:
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            schemes |= {last_name(target) for target in targets} - {None}
    return schemes


def is_login_error(node: ast.AST) -> bool:
    """HTTPException(...) with status 401 or 403, raised directly or through a variable."""
    if not (isinstance(node, ast.Call) and last_name(node.func) == "HTTPException"):
        return False
    named = [k.value for k in node.keywords if k.arg == "status_code"]
    status = (node.args or named or [None])[0]
    if isinstance(status, ast.Constant):
        return status.value in LOGIN_STATUSES
    return last_name(status) in LOGIN_STATUS_NAMES


def functions_in(tree: ast.AST) -> Iterator[FunctionNode]:
    return (n for n in ast.walk(tree) if isinstance(n, FunctionNode))


def get_route(function: FunctionNode, method: str = "get") -> ast.Call | None:
    """The route decorator of a function that has exactly one for this method."""
    routes = [
        d for d in function.decorator_list
        if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr == method
    ]
    return routes[0] if len(routes) == 1 else None


def last_name(node: ast.AST | None) -> str | None:
    """The last part of a name: "user" for both user and auth.user."""
    if isinstance(node, ast.Name):
        return node.id
    return node.attr if isinstance(node, ast.Attribute) else None


def depends_on(node: ast.AST | None) -> str | None:
    """The name inside Depends(name) or Security(name)."""
    if isinstance(node, ast.Call) and last_name(node.func) in {"Depends", "Security"}:
        named = [k.value for k in node.keywords if k.arg == "dependency"]
        return last_name((node.args or named or [None])[0])
    return None


def parameters_of(function: FunctionNode) -> list[tuple[ast.arg, ast.expr | None]]:
    """Every parameter with its default value, in source order."""
    args = function.args
    positional = args.posonlyargs + args.args
    defaults = [None] * (len(positional) - len(args.defaults)) + args.defaults
    pairs = list(zip(positional, defaults))
    pairs += [(args.vararg, None)] if args.vararg else []
    pairs += zip(args.kwonlyargs, args.kw_defaults)
    pairs += [(args.kwarg, None)] if args.kwarg else []
    return pairs


def parameter_dependency(arg: ast.arg, default: ast.expr | None) -> str | None:
    """The dependency in name=Depends(x) or name: Annotated[type, Depends(x)]."""
    annotation = arg.annotation
    if isinstance(annotation, ast.Subscript) and last_name(annotation.value) == "Annotated":
        for item in getattr(annotation.slice, "elts", []):
            if name := depends_on(item):
                return name
    return depends_on(default)
