"""Save every field that a visitor sends, instead of only the allowed ones."""

import ast
import json
from pathlib import Path

from plab.errors import LabError
from plab.login import FunctionNode, functions_in, get_route, last_name
from plab.recipes.base import Candidate, Reply, Visit
from plab.workspace import parse_project, remove_item

# Requests for the sample apps. This file stays outside the apps, so no lab contains it.
CHANGES = Path(__file__).parents[3] / "sample_apps" / "changes.json"


class UnprotectedField:
    id = "unprotected-field"
    title = "User can set protected fields"
    level = "hard"
    needs_sample = True  # only there does PatchLab know which fields are for staff
    owasp = "A08:2025 Software or Data Integrity Failures (CWE-915)"
    briefing = (
        "A user's page shows a value that only staff should be able to set. No staff member "
        "changed it."
    )
    hints = (
        'A visitor can send more than the form shows. The problem is somewhere in "{area}".',
        "Compare how {file} and the rest of the app decide which parts of a change to save. "
        "One place decides nothing.",
        "A model says which fields exist. It does not say who may change them. "
        "Ask where each route decides that.",
    )
    lesson = (
        "The route saved every field that the visitor sent. The page has fields for staff too, "
        "and nothing stopped a user from sending those."
    )
    prevention = (
        "List the fields that a user may change, or use a separate model that has only those. "
        "Listing the forbidden fields is weaker, because a field added later is open until "
        "someone remembers it. Add a test that sends a protected field and reads the page again."
    )
    open_message = (
        "The app works, but a user can still set a field that only staff should control."
    )
    broken_message = (
        "The app starts, but a user can no longer save an ordinary change to their own page."
    )
    real_problem = (
        "In {file}, the route function {function} seems to save fields that a user should not "
        "control."
    )

    def find(self, root: Path) -> list[Candidate]:
        return [
            Candidate(file, function.name, "patch", function.lineno, "include", "model_dump")
            for file, tree in parse_project(root)
            for function in functions_in(tree)
            if _find_allowed_fields(function)
        ]

    def plant(self, source: bytes, candidate: Candidate) -> bytes:
        try:
            for function in functions_in(ast.parse(source)):
                if (function.name, function.lineno) == (candidate.function, candidate.line):
                    if found := _find_allowed_fields(function):
                        arguments, index = found
                        planted = remove_item(source, [(a, a) for a in arguments], index)
                        ast.parse(planted)
                        return planted
        except (SyntaxError, ValueError):
            pass
        raise LabError("planting_failed", "The bug could not be planted in this place.")

    def visits(self, candidate: Candidate, sample: str) -> tuple[Visit, ...]:
        """A change without a login, an ordinary change, and an attack. Then read the page."""
        known = json.loads(CHANGES.read_text(encoding="utf-8")).get(sample, {})
        if candidate.function not in known:
            return ()
        page = known[candidate.function]
        headers, path = page["headers"], page["path"]
        return (
            Visit({}, path, method="patch", body=page["change"]),
            Visit(headers, path, method="patch", body=page["change"]),
            Visit(headers, path, tuple(page["saved"]), method="get"),
            Visit(headers, path, method="patch", body=page["attack"]),
            Visit(headers, path, tuple(page["stolen"]), method="get"),
        )

    # The status of the attack does not matter, because refusing the whole request is a good fix.

    def is_safe(self, replies: tuple[Reply, ...]) -> bool:
        without_login, _, _, _, after_attack = replies
        return (
            without_login.status in (401, 403)
            and after_attack.status == 200 and not after_attack.found
        )

    def is_open(self, replies: tuple[Reply, ...]) -> bool:
        without_login, _, _, _, after_attack = replies
        return 200 <= without_login.status < 300 or after_attack.found

    def still_works(self, replies: tuple[Reply, ...]) -> bool:
        _, change, after_change, _, after_attack = replies
        return after_change.found and all(
            200 <= reply.status < 300 for reply in (change, after_change, after_attack)
        )


def _find_allowed_fields(function: FunctionNode) -> tuple[list[ast.expr | ast.keyword], int] | None:
    """The arguments of a PATCH route's only model_dump(...), and which one is include={...}."""
    calls = [
        n for n in ast.walk(function)
        if isinstance(n, ast.Call) and last_name(n.func) == "model_dump"
    ]
    if get_route(function, "patch") is None or len(calls) != 1:
        return None
    arguments = sorted(
        [*calls[0].args, *calls[0].keywords], key=lambda n: (n.lineno, n.col_offset)
    )
    for index, argument in enumerate(arguments):
        if isinstance(argument, ast.keyword) and argument.arg == "include":
            fields = argument.value
            if isinstance(fields, (ast.Set, ast.List, ast.Tuple)) and all(
                isinstance(f, ast.Constant) and isinstance(f.value, str) for f in fields.elts
            ):
                return arguments, index
    return None
