"""Remove the check that a login has not ended yet, from one login function."""

import ast
import base64
import hashlib
import hmac
import json
import time
from pathlib import Path

from plab.errors import LabError
from plab.login import FunctionNode, functions_in, is_login_error
from plab.recipes.base import Candidate, Reply, Visit
from plab.workspace import last_condition, parse_project, remove_condition

# Demo keys of the sample apps. This file stays outside the apps, so no lab contains it.
SESSIONS = Path(__file__).parents[3] / "sample_apps" / "sessions.json"
TEN_MINUTES = 600


class ExpiredLogin:
    id = "expired-login"
    title = "Expired login is still accepted"
    level = "hard"
    needs_sample = True  # only there does PatchLab have a key to sign test logins
    owasp = "A07:2025 Authentication Failures (CWE-613)"
    briefing = (
        "A user says that an old device still opens their account, long after its login should "
        "have ended."
    )
    hints = (
        'A login can be real and still be too old. The problem is somewhere in "{area}".',
        "Compare how the login functions in {file} decide whether to let someone in. "
        "One asks fewer questions.",
        "A signature shows who made a token. It does not show that the token is still good. "
        "Ask what each token says about time, and who reads it.",
    )
    lesson = (
        "The function checked that the token was real, but not that it was still good, so a "
        "stolen or forgotten token worked forever."
    )
    prevention = (
        "Check the end time in one place that every login uses, such as the function that reads "
        "the token. Compare times in the same zone; time.time() avoids the question. Add a test "
        "with a token that ended a minute ago."
    )
    open_message = "The app works, but a login that should be refused still gets in."
    broken_message = "The app starts, but a user with a good login can no longer get in."
    real_problem = (
        "In {file}, the function {function} seems to check when a login ends, but it accepted one "
        "that had ended."
    )

    def find(self, root: Path) -> list[Candidate]:
        return [
            Candidate(file, function.name, "get", function.lineno, "time", "expires")
            for file, tree in parse_project(root)
            for function in functions_in(tree)
            if not function.decorator_list and len(_time_checks(function)) == 1
        ]

    def plant(self, source: bytes, candidate: Candidate) -> bytes:
        try:
            for function in functions_in(ast.parse(source)):
                if (function.name, function.lineno) == (candidate.function, candidate.line):
                    [check] = _time_checks(function)
                    planted = remove_condition(source, check)
                    ast.parse(planted)
                    return planted
        except (SyntaxError, ValueError):
            pass
        raise LabError("planting_failed", "The bug could not be planted in this place.")

    def visits(self, candidate: Candidate, sample: str) -> tuple[Visit, ...]:
        """No login, a forged one, a good one, and one that ended ten minutes ago.

        A login from last year would not do: a fix that mixes local time and UTC refuses it, but
        still accepts one that has just ended.
        """
        app = json.loads(SESSIONS.read_text(encoding="utf-8")).get(sample, {})
        login = app.get("logins", {}).get(candidate.function)
        if login is None:
            return ()

        def visit(seconds: int, key: str = app["key"]) -> Visit:
            return Visit({login["header"]: _token(login, seconds, key)}, login["path"])

        return (
            Visit({}, login["path"]), visit(TEN_MINUTES, "forged"),
            visit(TEN_MINUTES), visit(-TEN_MINUTES),
        )

    def is_safe(self, replies: tuple[Reply, ...]) -> bool:
        without_login, forged, _, ended = replies
        return all(reply.status in (401, 403) for reply in (without_login, forged, ended))

    def is_open(self, replies: tuple[Reply, ...]) -> bool:
        without_login, forged, _, ended = replies
        return any(200 <= reply.status < 300 for reply in (without_login, forged, ended))

    def still_works(self, replies: tuple[Reply, ...]) -> bool:
        return replies[2].status == 200


def _token(login: dict, seconds: int, key: str) -> str:
    """A token in the format of the sample apps' sessions.py."""
    data = {"name": login["name"], "kind": login["kind"], "expires": time.time() + seconds}
    text = base64.urlsafe_b64encode(json.dumps(data).encode()).decode()
    return f"{text}.{hmac.new(key.encode(), text.encode(), hashlib.sha256).hexdigest()}"


def _time_checks(function: FunctionNode) -> list[ast.If]:
    """Each `if` that only refuses a login because of the time."""
    return [
        node for node in ast.walk(function)
        if isinstance(node, ast.If) and not node.orelse and len(node.body) == 1
        and isinstance(node.body[0], ast.Raise) and is_login_error(node.body[0].exc)
        and _compares_time(last_condition(node.test))
    ]


def _compares_time(test: ast.expr) -> bool:
    return (
        isinstance(test, ast.Compare) and len(test.ops) == 1
        and isinstance(test.ops[0], (ast.Lt, ast.LtE, ast.Gt, ast.GtE))
        and any(ast.unparse(side) == "time.time()" for side in (test.left, test.comparators[0]))
    )
