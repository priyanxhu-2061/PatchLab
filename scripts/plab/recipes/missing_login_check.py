"""Remove the login check from one GET route."""

import ast
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from plab.errors import LabError
from plab.login import (
    FunctionNode, depends_on, find_login_functions, functions_in, parameter_dependency, parameters_of,
)
from plab.recipes.base import Candidate, Visit
from plab.workspace import parse_project


class MissingLoginCheck:
    id = "missing-login-check"
    title = "Missing login check"
    level = "easy"
    owasp = "A07:2025 Authentication Failures (CWE-306)"
    briefing = "A tester says they could read private information without logging in."
    hints = (
        "Look at how the app decides who may call each route. "
        'The problem is somewhere in "{area}".',
        "Compare the routes in {file} with the other routes in the app. One is treated differently.",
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
    open_message = "The app works, but private information is still open to visitors."
    real_problem = (
        "In {file}, the route function {function} seems to require a login, but it answered a "
        "visitor who was not logged in."
    )

    def find(self, root: Path) -> list[Candidate]:
        trees = dict(parse_project(root))
        logins = find_login_functions(root)
        candidates = []
        for file, tree in trees.items():
            for function in functions_in(tree):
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
            for function in functions_in(ast.parse(source)):
                if (function.name, function.lineno) == (candidate.function, candidate.line):
                    for dependency in _dependencies(function):
                        if dependency.name == candidate.check:
                            planted = _remove(source, dependency.siblings, dependency.index)
                            ast.parse(planted)
                            return planted
        except (SyntaxError, ValueError):
            pass
        raise LabError("planting_failed", "The bug could not be planted in this place.")

    def visits(self, candidate: Candidate, sample: str) -> tuple[Visit, ...]:
        return Visit({}), Visit({"Authorization": "Bearer patchlab-invalid"})

    def is_safe(self, statuses: tuple[int, ...]) -> bool:
        return all(status in (401, 403) for status in statuses)

    def is_open(self, statuses: tuple[int, ...]) -> bool:
        return any(200 <= status < 300 for status in statuses)

    def still_works(self, statuses: tuple[int, ...]) -> bool:
        return True  # only the project knows a real login, so its own tests cover this


@dataclass(frozen=True)
class _Dependency:
    """One Depends(...) of a route, and the comma-separated list to remove it from."""

    name: str
    parameter: str | None
    siblings: list[tuple[ast.AST, ast.AST]]  # first and last node of each item
    index: int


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
                if name := depends_on(item):
                    # An empty dependencies=[] would give the bug away, so drop it whole.
                    siblings, at = (items, index) if len(items) > 1 else (arguments, position)
                    yield _Dependency(name, None, [(n, n) for n in siblings], at)
    parameters = parameters_of(function)
    for index, (arg, default) in enumerate(parameters):
        if name := parameter_dependency(arg, default):
            yield _Dependency(name, arg.arg, [(a, d or a) for a, d in parameters], index)


def _is_used(parameter: str | None, function: FunctionNode) -> bool:
    return parameter is not None and any(
        isinstance(node, ast.Name) and node.id == parameter
        for statement in function.body for node in ast.walk(statement)
    )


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
