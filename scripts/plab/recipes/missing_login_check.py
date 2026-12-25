"""Remove the login check from one GET route."""

import ast
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

from plab.errors import LabError
from plab.recipes.base import Candidate
from plab.workspace import project_files

FunctionNode = ast.FunctionDef | ast.AsyncFunctionDef

LOGIN_STATUSES = {401, 403}
LOGIN_STATUS_NAMES = {"HTTP_401_UNAUTHORIZED", "HTTP_403_FORBIDDEN"}
TEST_FOLDERS = {"test", "tests"}


class MissingLoginCheck:
    id = "missing-login-check"
    title = "Missing login check"
    level = "easy"
    owasp = "A07:2025 Authentication Failures (CWE-306)"
    briefing = "A tester says they could read private information without logging in."
    hints = (
        "Look at how the app decides who may call each route. "
        'The problem is somewhere in "{area}".',
        "Compare the routes in {file} with each other. One is treated differently.",
        "A route is only protected if something checks the visitor before the function runs. "
        "Ask what runs first on each route.",
    )
    lesson = (
        "One route did not check who was calling, so anyone who knew its address could read "
        "private data. The other routes were safe, which made the gap easy to miss."
    )
    prevention = (
        "Protect whole routers by default, for example with APIRouter(dependencies=[...]), and "
        "make public routes the exception. Add a test that calls every private route without "
        "a token and expects 401."
    )

    def find(self, root: Path) -> list[Candidate]:
        trees = dict(_parse_project(root))
        logins = _login_functions(trees.values())
        candidates = []
        for file, tree in trees.items():
            for function in _functions(tree):
                checks = [c for c in _dependencies(function) if c.name in logins]
                # With two login checks, removing one would leave the route protected.
                if len(checks) == 1 and not _is_used(checks[0].parameter, function):
                    form = "parameter" if checks[0].parameter else "decorator"
                    candidates.append(Candidate(
                        file, function.name, "get", function.lineno, form, checks[0].name,
                    ))
        return candidates

    def plant(self, source: bytes, candidate: Candidate) -> bytes:
        try:
            for function in _functions(ast.parse(source)):
                if (function.name, function.lineno) == (candidate.function, candidate.line):
                    for dependency in _dependencies(function):
                        if dependency.name == candidate.check:
                            planted = _remove(source, dependency.siblings, dependency.index)
                            ast.parse(planted)
                            return planted
        except (SyntaxError, ValueError):
            pass
        raise LabError("planting_failed", "The bug could not be planted in this place.")


@dataclass(frozen=True)
class _Dependency:
    """One Depends(...) of a route, and the comma-separated list to remove it from."""

    name: str
    parameter: str | None
    siblings: list[tuple[ast.AST, ast.AST]]  # first and last node of each item
    index: int


def _parse_project(root: Path) -> Iterator[tuple[str, ast.Module]]:
    for file in project_files(root):
        path = file.relative_to(root)
        is_test = (
            TEST_FOLDERS.intersection(path.parts[:-1])
            or file.name.startswith("test_") or file.name.endswith("_test.py")
            or file.name == "conftest.py"
        )
        if file.suffix != ".py" or is_test:
            continue
        source = file.read_bytes()
        try:
            source.decode("utf-8")  # planting relies on UTF-8 byte offsets
            yield path.as_posix(), ast.parse(source)
        except (SyntaxError, ValueError):
            continue


def _functions(tree: ast.Module) -> Iterator[FunctionNode]:
    return (n for n in ast.walk(tree) if isinstance(n, FunctionNode))


def _last_name(node: ast.AST | None) -> str | None:
    """The last part of a name: "user" for both user and auth.user."""
    if isinstance(node, ast.Name):
        return node.id
    return node.attr if isinstance(node, ast.Attribute) else None


def _depends_on(node: ast.AST | None) -> str | None:
    """The name inside Depends(name) or Security(name)."""
    if isinstance(node, ast.Call) and _last_name(node.func) in {"Depends", "Security"}:
        named = [k.value for k in node.keywords if k.arg == "dependency"]
        return _last_name((node.args or named or [None])[0])
    return None


def _parameters(function: FunctionNode) -> list[tuple[ast.arg, ast.expr | None]]:
    """Every parameter with its default value, in source order."""
    args = function.args
    positional = args.posonlyargs + args.args
    defaults = [None] * (len(positional) - len(args.defaults)) + args.defaults
    pairs = list(zip(positional, defaults))
    pairs += [(args.vararg, None)] if args.vararg else []
    pairs += zip(args.kwonlyargs, args.kw_defaults)
    pairs += [(args.kwarg, None)] if args.kwarg else []
    return pairs


def _parameter_dependency(arg: ast.arg, default: ast.expr | None) -> str | None:
    """The dependency in name=Depends(x) or name: Annotated[type, Depends(x)]."""
    annotation = arg.annotation
    if isinstance(annotation, ast.Subscript) and _last_name(annotation.value) == "Annotated":
        for item in getattr(annotation.slice, "elts", []):
            if name := _depends_on(item):
                return name
    return _depends_on(default)


def _dependencies(function: FunctionNode) -> Iterator[_Dependency]:
    """The dependencies of a function with exactly one route decorator, for GET."""
    routes = [
        d for d in function.decorator_list
        if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr == "get"
    ]
    if len(routes) != 1:
        return
    arguments = sorted(
        [*routes[0].args, *routes[0].keywords], key=lambda n: (n.lineno, n.col_offset)
    )
    for position, argument in enumerate(arguments):
        if (
            isinstance(argument, ast.keyword) and argument.arg == "dependencies"
            and isinstance(argument.value, (ast.List, ast.Tuple))
        ):
            items = argument.value.elts
            for index, item in enumerate(items):
                if name := _depends_on(item):
                    # An empty dependencies=[] would give the bug away, so drop it whole.
                    siblings, at = (items, index) if len(items) > 1 else (arguments, position)
                    yield _Dependency(name, None, [(n, n) for n in siblings], at)
    parameters = _parameters(function)
    for index, (arg, default) in enumerate(parameters):
        if name := _parameter_dependency(arg, default):
            yield _Dependency(name, arg.arg, [(a, d or a) for a, d in parameters], index)


def _is_used(parameter: str | None, function: FunctionNode) -> bool:
    return parameter is not None and any(
        isinstance(node, ast.Name) and node.id == parameter
        for statement in function.body for node in ast.walk(statement)
    )


def _login_functions(trees: Iterable[ast.Module]) -> set[str]:
    """Names of functions that reject visitors who are not logged in."""
    trees = list(trees)
    schemes = set().union(*map(_security_schemes, trees))
    needs: dict[str, set[str]] = {}
    logins = set()
    for tree in trees:
        for function in _functions(tree):
            dependencies = {_parameter_dependency(a, d) for a, d in _parameters(function)}
            needs.setdefault(function.name, set()).update(dependencies - {None})
            if dependencies & schemes or any(map(_is_login_error, ast.walk(function))):
                logins.add(function.name)
    while more := {name for name, used in needs.items() if used & logins} - logins:
        logins |= more
    return logins


def _security_schemes(tree: ast.Module) -> set[str]:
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
        from_module = isinstance(made_by, ast.Attribute) and _last_name(made_by.value) in modules
        if from_module or _last_name(made_by) in classes:
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            schemes |= {_last_name(target) for target in targets} - {None}
    return schemes


def _is_login_error(node: ast.AST) -> bool:
    """HTTPException(...) with status 401 or 403, raised directly or through a variable."""
    if not (isinstance(node, ast.Call) and _last_name(node.func) == "HTTPException"):
        return False
    named = [k.value for k in node.keywords if k.arg == "status_code"]
    status = (node.args or named or [None])[0]
    if isinstance(status, ast.Constant):
        return status.value in LOGIN_STATUSES
    return _last_name(status) in LOGIN_STATUS_NAMES


def _remove(source: bytes, items: list[tuple[ast.AST, ast.AST]], index: int) -> bytes:
    """Remove one item from a comma-separated list, together with one comma."""
    line_starts = [0]
    for line in source.splitlines(keepends=True):
        line_starts.append(line_starts[-1] + len(line))

    def start(i: int) -> int:
        return line_starts[items[i][0].lineno - 1] + items[i][0].col_offset

    def end(i: int) -> int:
        return line_starts[items[i][1].end_lineno - 1] + items[i][1].end_col_offset

    if index + 1 < len(items):
        return source[:start(index)] + source[start(index + 1):]
    if index > 0:
        return source[:end(index - 1)] + source[end(index):]
    rest = source[end(index):]
    if rest.lstrip().startswith(b","):
        rest = rest.lstrip()[1:]
    return source[:start(index)] + rest
