"""Find routes that may be missing a login check. Only reads files, and never runs the project."""

import ast
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import asdict, dataclass, field
from pathlib import Path, PurePosixPath

from plab import store
from plab.errors import LabError
from plab.lab import check_project
from plab.login import (
    LOGIN_STATUS_NAMES, LOGIN_STATUSES, FunctionNode, functions_in, is_login_error, last_name,
    parameters_of, security_schemes,
)
from plab.workspace import parse_project

NOTE = (
    "This checks only for missing login checks. No findings does not mean the project is secure."
)
METHODS = {"get", "post", "put", "patch", "delete"}
PUBLIC_ENDINGS = {
    "login", "logout", "register", "signup", "token", "refresh", "health", "docs", "redoc",
    "openapi.json",
}
# Common middleware that never checks a login, so it does not make a finding less certain.
OTHER_MIDDLEWARE = {
    "CORSMiddleware", "GZipMiddleware", "TrustedHostMiddleware", "HTTPSRedirectMiddleware",
    "SessionMiddleware", "ProxyHeadersMiddleware",
}


@dataclass(frozen=True)
class Finding:
    file: str
    line: int
    function: str
    method: str
    path: str  # as written in the decorator
    confidence: str  # "likely" or "possible"
    reason: str


def scan_project(root: Path) -> list[Finding]:
    return _scan(root)[1]


def scan_report(root: Path) -> dict:
    routes, findings = _scan(root)
    return {"routes_checked": routes, "findings": [asdict(f) for f in findings], "note": NOTE}


def _scan(root: Path) -> tuple[int, list[Finding]]:
    root = check_project(root)
    if root.is_relative_to(store.home().resolve()):
        raise LabError(
            "lab_copy", "This folder is a PatchLab lab. Scanning it would give the answer away."
        )
    trees = dict(parse_project(root))
    logins = _login_names(list(trees.values()))
    if not logins:
        raise LabError(
            "no_login_checks",
            "PatchLab found no login check in this project, so it cannot tell which routes should "
            "have one. Either the app has no login, or it uses a style PatchLab does not know.",
        )
    app = _App(trees, logins)
    routes = [route for file in trees for route in app.routes(file)]
    return len(routes), _judge(routes, app.has_own_middleware())


@dataclass(frozen=True)
class _Route:
    file: str
    line: int
    function: str
    method: str
    path: str
    protected: bool
    public: bool
    resolved: bool  # whether it is known how the route's router is included


def _judge(routes: list[_Route], middleware: bool) -> list[Finding]:
    by_file = defaultdict(list)
    for route in routes:
        if not route.public:
            by_file[route.file].append(route)
    findings = []
    for neighbours in by_file.values():
        protected = sum(route.protected for route in neighbours)
        others = len(neighbours) - 1
        for route in neighbours:
            if route.protected:
                continue
            reason = (
                f"No login check was found. {protected} of {others} other private routes in this "
                "file have one."
            )
            likely = others > 0 and protected * 2 >= others
            if middleware:
                likely = False
                reason += " The app uses its own middleware, which may check the login."
            if not route.resolved:
                likely = False
                reason += (
                    " PatchLab could not tell how this router is included, and it may be "
                    "protected there."
                )
            findings.append(Finding(
                route.file, route.line, route.function, route.method, route.path,
                "likely" if likely else "possible", reason,
            ))
    return sorted(findings, key=lambda f: (f.confidence != "likely", f.file, f.line))


# --- Which names stand for a login check ---


def _login_names(trees: list[ast.Module]) -> set[str]:
    """Functions, classes, type aliases and variables that reject visitors without a login.

    This knows more styles than login.find_login_functions, which labs use: labs need a check
    that can be cut out cleanly, while the scan only has to recognize it.
    """
    is_error = _LoginErrors(trees)
    schemes = set().union(*map(security_schemes, trees))
    direct, needs = set(), defaultdict(set)
    for tree in trees:
        for node in ast.walk(tree):
            if isinstance(node, FunctionNode | ast.ClassDef):
                # A factory such as require_role("ADMIN") holds its check in an inner function.
                if any(map(is_error, ast.walk(node))) and not is_error.is_class(node):
                    direct.add(node.name)
                for function in functions_in(node):
                    needs[node.name] |= _parameter_names(function)
            elif isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                name = node.targets[0].id
                if isinstance(node.value, ast.Subscript):  # Alias = Annotated[User, Depends(x)]
                    needs[name] |= _dependency_names(node.value)
        for node in tree.body:  # admin = require_role("ADMIN")
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        needs[target.id].add(last_name(node.value.func))
    known = direct | schemes
    while more := {name for name, used in needs.items() if used & known} - known:
        known |= more
    return known if known - schemes else set()


class _LoginErrors:
    """Recognizes HTTPException(401) and the project's own error classes with 401 or 403."""

    def __init__(self, trees: list[ast.Module]):
        classes = [n for tree in trees for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
        self.names: set[str] = set()
        while more := {
            c.name for c in classes for base in map(last_name, c.bases)
            if base and (base.endswith(("Exception", "Error")) or base in self.names)
        } - self.names:
            self.names |= more
        # Classes such as NotLoggedIn, whose status is written inside the class.
        self.fixed = {
            c.name for c in classes
            if c.name in self.names and any(map(_is_login_status, ast.walk(c)))
        }

    def is_class(self, node: ast.AST) -> bool:
        return isinstance(node, ast.ClassDef) and node.name in self.names

    def __call__(self, node: ast.AST) -> bool:
        if isinstance(node, ast.Raise) and last_name(node.exc) in self.fixed:
            return True
        if not isinstance(node, ast.Call):
            return False
        name = last_name(node.func)
        values = [*node.args, *(k.value for k in node.keywords)]
        return is_login_error(node) or name in self.fixed or (
            name in self.names and any(map(_is_login_status, values))
        )


def _is_login_status(node: ast.AST) -> bool:
    if isinstance(node, ast.Constant):
        return type(node.value) is int and node.value in LOGIN_STATUSES
    return last_name(node) in LOGIN_STATUS_NAMES


def _dependency_names(node: ast.AST) -> set[str]:
    """Every x in Depends(x), Depends(x(...)) or Security(x) inside this code."""
    names = set()
    for call in ast.walk(node):
        if isinstance(call, ast.Call) and last_name(call.func) in {"Depends", "Security"}:
            named = [k.value for k in call.keywords if k.arg == "dependency"]
            for value in (call.args or named)[:1]:
                names.add(last_name(value.func if isinstance(value, ast.Call) else value))
    return names - {None}


def _parameter_names(function: FunctionNode) -> set[str]:
    """Dependencies of the parameters, and the names in their types, which may be aliases."""
    names = set()
    for arg, default in parameters_of(function):
        for node in (arg.annotation, default):
            if node is not None:
                names |= _dependency_names(node)
        if arg.annotation is not None:
            names |= {last_name(node) for node in ast.walk(arg.annotation)}
    return names - {None}


# --- Routers, and how they are included ---

RouterKey = tuple[str, str]  # file and variable


@dataclass
class _Router:
    is_app: bool
    prefix: str
    protected: bool
    # Where it is included: the parent, and whether that line adds a login check.
    included: list[tuple[RouterKey | None, bool]] = field(default_factory=list)


class _App:
    def __init__(self, trees: dict[str, ast.Module], logins: set[str]):
        self.trees = trees
        self.logins = logins
        self.is_error = _LoginErrors(list(trees.values()))
        self.modules = {file: _module_parts(file) for file in trees}
        self.imports = {file: self._imports(file) for file in trees}
        self.lists = {
            file: {
                node.targets[0].id: node.value for node in tree.body
                if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
                and isinstance(node.value, (ast.List, ast.Tuple))
            }
            for file, tree in trees.items()
        }
        self.routers: dict[RouterKey, _Router] = {}
        for file, tree in trees.items():
            self._find_routers(file, tree)
        for file, tree in trees.items():
            self._find_inclusions(file, tree)

    def _find_routers(self, file: str, tree: ast.Module) -> None:
        for node in ast.walk(tree):
            if not (
                isinstance(node, (ast.Assign, ast.AnnAssign)) and isinstance(node.value, ast.Call)
                and last_name(node.value.func) in {"APIRouter", "FastAPI"}
            ):
                continue
            target = node.targets[0] if isinstance(node, ast.Assign) else node.target
            if isinstance(target, ast.Name):
                self.routers[file, target.id] = _Router(
                    is_app=last_name(node.value.func) == "FastAPI",
                    prefix=_text(_keyword(node.value, "prefix")) or "",
                    protected=self._has_login(file, node.value),
                )

    def _find_inclusions(self, file: str, tree: ast.Module) -> None:
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "include_router"
            ):
                target = node.args[0] if node.args else _keyword(node, "router")
                if key := self._resolve(file, target):
                    parent = self._resolve(file, node.func.value)
                    self.routers[key].included.append((parent, self._has_login(file, node)))

    def _has_login(self, file: str, call: ast.Call) -> bool:
        """Whether dependencies=[...] in this call contains a login check."""
        value = _keyword(call, "dependencies")
        if isinstance(value, ast.Name):
            value = self.lists[file].get(value.id)
        return value is not None and bool(_dependency_names(value) & self.logins)

    def _imports(self, file: str) -> dict[str, tuple[str, ...]]:
        """Local name -> the dotted path it stands for, as parts."""
        names = {}
        package = self.modules[file]
        if not file.endswith("__init__.py"):
            package = package[:-1]
        for node in ast.walk(self.trees[file]):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    parts = tuple(alias.name.split("."))
                    names[alias.asname or parts[0]] = parts if alias.asname else parts[:1]
            elif isinstance(node, ast.ImportFrom):
                base = tuple(node.module.split(".")) if node.module else ()
                if node.level:
                    base = package[:len(package) - node.level + 1] + base
                for alias in node.names:
                    names[alias.asname or alias.name] = (*base, alias.name)
        return names

    def _resolve(self, file: str, node: ast.AST | None, depth: int = 5) -> RouterKey | None:
        """The router that an expression such as router or reports.router stands for."""
        parts = _dotted(node)
        return self._resolve_parts(file, parts, depth) if parts else None

    def _resolve_parts(self, file: str, parts: tuple[str, ...], depth: int) -> RouterKey | None:
        if len(parts) == 1 and (file, parts[0]) in self.routers:
            return file, parts[0]
        if depth == 0 or parts[0] not in self.imports[file]:
            return None
        *module, name = (*self.imports[file][parts[0]], *parts[1:])
        found = self._module_file(tuple(module), file)
        return self._resolve_parts(found, (name,), depth - 1) if found else None

    def _module_file(self, module: tuple[str, ...], importer: str) -> str | None:
        """The project file of a module. The project may keep its code in a subfolder."""
        def closeness(file: str) -> int:
            shared = 0
            for a, b in zip(self.modules[file], self.modules[importer]):
                if a != b:
                    break
                shared += 1
            return shared

        matches = [f for f, p in self.modules.items() if module and p[-len(module):] == module]
        return max(matches, key=closeness, default=None)

    def _state(self, key: RouterKey | None, seen: frozenset = frozenset()) -> tuple[bool, bool]:
        """Whether every way to reach this router has a login check, and whether that is known."""
        if key is None or key in seen:
            return False, False
        router = self.routers[key]
        if router.protected or router.is_app:
            return router.protected, True
        if not router.included:
            return False, False
        ways = []
        for parent, has_login in router.included:
            ways.append((True, True) if has_login else self._state(parent, seen | {key}))
        return all(protected for protected, _ in ways), all(known for _, known in ways)

    def routes(self, file: str) -> Iterator[_Route]:
        for function in functions_in(self.trees[file]):
            for call in function.decorator_list:
                if not (
                    isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
                    and call.func.attr in METHODS
                ):
                    continue
                key = self._resolve(file, call.func.value)
                node = call.args[0] if call.args else _keyword(call, "path")
                path = _text(node)
                if key is None and (path is None or path[:1] not in ("", "/")):
                    continue  # another decorator, such as mock.patch("module.name")
                inherited, resolved = self._state(key)
                yield _Route(
                    file, function.lineno, function.name, call.func.attr,
                    path if path is not None else ast.unparse(node) if node else "",
                    protected=(
                        inherited or self._has_login(file, call) or self._checks_itself(function)
                    ),
                    public=path is not None and self._is_public(key, path),
                    resolved=resolved,
                )

    def _checks_itself(self, function: FunctionNode) -> bool:
        """Whether the route's parameters or its own code check the login."""
        if _parameter_names(function) & self.logins:
            return True
        return any(
            self.is_error(node) or (
                isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id in self.logins
            )
            for statement in function.body for node in ast.walk(statement)
        )

    def _is_public(self, key: RouterKey | None, path: str) -> bool:
        router = self.routers.get(key)
        full = ((router.prefix if router else "") + path).rstrip("/")
        if not full:
            return router is not None and router.is_app
        return full.rsplit("/", 1)[-1] in PUBLIC_ENDINGS

    def has_own_middleware(self) -> bool:
        for tree in self.trees.values():
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                name = last_name(node.func)
                if name == "middleware" and isinstance(node.func, ast.Attribute):
                    return True
                if name in {"add_middleware", "Middleware"} and node.args:
                    if last_name(node.args[0]) not in OTHER_MIDDLEWARE:
                        return True
        return False


def _module_parts(file: str) -> tuple[str, ...]:
    parts = PurePosixPath(file).with_suffix("").parts
    return parts[:-1] if parts[-1] == "__init__" else parts


def _keyword(call: ast.Call, name: str) -> ast.expr | None:
    return next((k.value for k in call.keywords if k.arg == name), None)


def _text(node: ast.AST | None) -> str | None:
    is_text = isinstance(node, ast.Constant) and isinstance(node.value, str)
    return node.value if is_text else None


def _dotted(node: ast.AST | None) -> tuple[str, ...]:
    """("app", "routers", "router") for app.routers.router, or nothing for other code."""
    if isinstance(node, ast.Name):
        return (node.id,)
    if isinstance(node, ast.Attribute) and (before := _dotted(node.value)):
        return (*before, node.attr)
    return ()
