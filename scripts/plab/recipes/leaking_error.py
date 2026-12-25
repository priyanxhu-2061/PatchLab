"""Send the text of an internal error to the visitor, instead of a safe message."""

import ast
import json
from pathlib import Path

from plab.errors import LabError
from plab.login import FunctionNode, functions_in, get_route, last_name
from plab.recipes.base import Candidate, Reply, Visit
from plab.workspace import byte_range, parse_project

# Requests for the sample apps. This file stays outside the apps, so no lab contains it.
FAILURES = Path(__file__).parents[3] / "sample_apps" / "failures.json"


class LeakingError:
    id = "leaking-error"
    title = "Error message reveals internal details"
    level = "easy"
    needs_sample = True  # only there does PatchLab know how to make a route fail
    owasp = "A10:2025 Mishandling of Exceptional Conditions (CWE-209)"
    briefing = (
        "A tester says that an error message told them something about how the app works inside."
    )
    hints = (
        "Think about what visitors see when something goes wrong. "
        'The problem is somewhere in "{area}".',
        "Compare what {file} and the rest of the app send back after an error. "
        "One answer says too much.",
        "An error has two readers: the developer and the visitor. Ask which details each of them "
        "needs, and where each should find them.",
    )
    lesson = (
        "The route sent the text of an internal error to the visitor. Such text can contain "
        "folders, table names and server names, which help an attacker."
    )
    prevention = (
        "Write the error to the log, and send a short message of your own. Add a test that makes "
        "the route fail and checks the message."
    )
    open_message = (
        "The app works, but an error message still tells visitors about the inside of the app."
    )
    broken_message = (
        "The app starts, but a request that worked before now fails, or a failure is no longer "
        "handled."
    )
    real_problem = (
        "In {file}, the route function {function} seems to show visitors the text of an internal "
        "error."
    )

    def find(self, root: Path) -> list[Candidate]:
        return [
            Candidate(file, function.name, "get", function.lineno, "handler", found[0])
            for file, tree in parse_project(root)
            for function in functions_in(tree)
            if (found := _find_message(function))
        ]

    def plant(self, source: bytes, candidate: Candidate) -> bytes:
        try:
            for function in functions_in(ast.parse(source)):
                if (function.name, function.lineno) == (candidate.function, candidate.line):
                    # Disguise may have renamed the error, so use its name in this source.
                    if found := _find_message(function):
                        name, message = found
                        start, end = byte_range(source, message)
                        planted = source[:start] + f"str({name})".encode() + source[end:]
                        ast.parse(planted)
                        return planted
        except (SyntaxError, ValueError):
            pass
        raise LabError("planting_failed", "The bug could not be planted in this place.")

    def visits(self, candidate: Candidate, sample: str) -> tuple[Visit, ...]:
        """A failing request without a login, one that works, and the failing one with a login."""
        known = json.loads(FAILURES.read_text(encoding="utf-8")).get(sample, {})
        if candidate.function not in known:
            return ()
        failure = known[candidate.function]
        headers, works, fails = failure["headers"], failure["works"], failure["fails"]
        return (
            Visit({}, fails), Visit(headers, works), Visit(headers, fails, tuple(failure["hidden"]))
        )

    def is_safe(self, replies: tuple[Reply, ...]) -> bool:
        without_login, _, failed = replies
        return without_login.status in (401, 403) and not failed.leaked

    def is_open(self, replies: tuple[Reply, ...]) -> bool:
        without_login, _, failed = replies
        return 200 <= without_login.status < 300 or failed.leaked

    def still_works(self, replies: tuple[Reply, ...]) -> bool:
        _, ordinary, failed = replies
        return ordinary.status == 200 and failed.status not in (0, 500)


def _find_message(function: FunctionNode) -> tuple[str, ast.Constant] | None:
    """The caught error's name and the message, if a GET route has one handler with a message."""
    handlers = [n for n in ast.walk(function) if isinstance(n, ast.ExceptHandler)]
    if get_route(function) is None or len(handlers) != 1 or handlers[0].name is None:
        return None
    name, nodes = handlers[0].name, list(ast.walk(handlers[0]))
    # If nothing used the name yet, a leftover "as error" would point at the bug.
    if not any(isinstance(n, ast.Name) and n.id == name for n in nodes):
        return None
    raised = [n.exc for n in nodes if isinstance(n, ast.Raise)]
    if len(raised) != 1 or not isinstance(raised[0], ast.Call):
        return None
    [call] = raised
    if last_name(call.func) != "HTTPException":
        return None
    messages = [*call.args[1:2], *(k.value for k in call.keywords if k.arg == "detail")]
    if len(messages) != 1 or not isinstance(messages[0], ast.Constant):
        return None
    return (name, messages[0]) if isinstance(messages[0].value, str) else None
