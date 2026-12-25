"""Remove the check that a record belongs to the logged-in user, from one GET route."""

import ast
import json
from pathlib import Path

from plab.errors import LabError
from plab.login import (
    FunctionNode, find_login_functions, functions_in, get_route, last_name, parameter_dependency,
    parameters_of,
)
from plab.recipes.base import Candidate, Reply, Visit, status_of
from plab.workspace import byte_range, parse_project

# Test users and their records. This file stays outside the apps, so no lab contains it.
VISITORS = Path(__file__).parents[3] / "sample_apps" / "visitors.json"
REFUSED = {403, 404}
REFUSED_NAMES = {"HTTP_403_FORBIDDEN", "HTTP_404_NOT_FOUND"}


class MissingOwnerCheck:
    id = "missing-owner-check"
    title = "Missing owner check"
    level = "medium"
    needs_sample = True  # only there does PatchLab know two users and their records
    owasp = "A01:2025 Broken Access Control (CWE-639)"
    briefing = "A user says they opened a record that belongs to someone else."
    hints = (
        "Imagine two users who are both logged in. "
        'The problem is somewhere in "{area}".',
        "Compare how the routes in {file} and the rest of the app use the logged-in user. "
        "One is treated differently.",
        "A login shows who the visitor is. It does not show that the record is theirs. "
        "Ask where each route compares the two.",
    )
    lesson = (
        "The route checked that the visitor was logged in, but not that the record was theirs. "
        "Changing the number in the address was enough to open other people's records."
    )
    prevention = (
        "Look records up by ID and owner together, for example find_order(order_id, owner=user), "
        "so that nobody can forget the check. Add a test in which one user asks for another "
        "user's record and expects 404."
    )
    open_message = "The app works, but a user can still open someone else's record."
    broken_message = "The app starts, but a user can no longer open their own record."
    real_problem = (
        "In {file}, the route function {function} seems to check who owns a record, but it "
        "answered another user."
    )

    def find(self, root: Path) -> list[Candidate]:
        logins = find_login_functions(root)
        candidates = []
        for file, tree in parse_project(root):
            for function in functions_in(tree):
                users = _login_parameters(function, logins)
                if len(users) != 1 or not _is_record_route(function):
                    continue
                [(user, login)] = users.items()
                checks = _owner_checks(function, user)
                if len(checks) == 1:
                    form = "guard" if isinstance(checks[0].test, ast.Compare) else "condition"
                    candidates.append(
                        Candidate(file, function.name, "get", function.lineno, form, login)
                    )
        return candidates

    def plant(self, source: bytes, candidate: Candidate) -> bytes:
        try:
            for function in functions_in(ast.parse(source)):
                if (function.name, function.lineno) == (candidate.function, candidate.line):
                    [user] = _login_parameters(function, {candidate.check})
                    [check] = _owner_checks(function, user)
                    planted = _remove(source, check)
                    ast.parse(planted)
                    return planted
        except (SyntaxError, ValueError):
            pass
        raise LabError("planting_failed", "The bug could not be planted in this place.")

    def visits(self, candidate: Candidate, sample: str) -> tuple[Visit, ...]:
        """Someone else's record without a login, then one's own, then someone else's."""
        known = json.loads(VISITORS.read_text(encoding="utf-8")).get(sample, {})
        if candidate.function not in known:
            return ()
        visitor = known[candidate.function]
        headers, own, other = visitor["headers"], visitor["own"], visitor["other"]
        return Visit({}, other), Visit(headers, own), Visit(headers, other)

    def is_safe(self, replies: tuple[Reply, ...]) -> bool:
        without_login, _, other = map(status_of, replies)
        return without_login in (401, 403) and other in REFUSED

    def is_open(self, replies: tuple[Reply, ...]) -> bool:
        without_login, _, other = map(status_of, replies)
        return any(200 <= status < 300 for status in (without_login, other))

    def still_works(self, replies: tuple[Reply, ...]) -> bool:
        return replies[1].status == 200


def _is_record_route(function: FunctionNode) -> bool:
    """Whether the function has one route decorator, for GET, with a path such as /orders/{id}."""
    route = get_route(function)
    if route is None:
        return False
    paths = [*route.args[:1], *(k.value for k in route.keywords if k.arg == "path")]
    return any(isinstance(p, ast.Constant) and "{" in str(p.value) for p in paths)


def _login_parameters(function: FunctionNode, logins: set[str]) -> dict[str, str]:
    """Parameter name -> login function."""
    found = {a.arg: parameter_dependency(a, d) for a, d in parameters_of(function)}
    return {name: login for name, login in found.items() if login in logins}


def _owner_checks(function: FunctionNode, user: str) -> list[ast.If]:
    """Each `if` that only refuses visitors who do not own the record."""
    return [
        node for node in ast.walk(function)
        if isinstance(node, ast.If) and not node.orelse and len(node.body) == 1
        and _is_refusal(node.body[0]) and _compares_owner(_last_condition(node.test), user)
    ]


def _last_condition(test: ast.expr) -> ast.expr:
    if isinstance(test, ast.BoolOp) and isinstance(test.op, ast.Or):
        return test.values[-1]
    return test


def _compares_owner(test: ast.expr, user: str) -> bool:
    """Whether this is `record != user`, with the user on exactly one side."""
    if not (isinstance(test, ast.Compare) and [type(op) for op in test.ops] == [ast.NotEq]):
        return False
    sides = [test.left, test.comparators[0]]
    with_user = [
        any(isinstance(n, ast.Name) and n.id == user for n in ast.walk(side)) for side in sides
    ]
    return sorted(with_user) == [False, True] and not any(
        isinstance(side, ast.Constant) for side in sides
    )


def _is_refusal(node: ast.stmt) -> bool:
    call = node.exc if isinstance(node, ast.Raise) else None
    if not (isinstance(call, ast.Call) and last_name(call.func) == "HTTPException"):
        return False
    named = [k.value for k in call.keywords if k.arg == "status_code"]
    status = (call.args or named or [None])[0]
    if isinstance(status, ast.Constant):
        return status.value in REFUSED
    return last_name(status) in REFUSED_NAMES


def _remove(source: bytes, check: ast.If) -> bytes:
    if isinstance(check.test, ast.BoolOp):
        kept, removed = check.test.values[-2:]
        start, end = byte_range(source, kept)[1], byte_range(source, removed)[1]
        return source[:start] + source[end:]
    lines = source.splitlines(keepends=True)
    return b"".join(lines[:check.lineno - 1] + lines[check.end_lineno:])
