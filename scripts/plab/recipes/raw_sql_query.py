"""Put a visitor's text into a database query, instead of passing it as a parameter."""

import ast
import json
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlencode

from plab.errors import LabError
from plab.login import FunctionNode, functions_in, get_route, last_name, parameters_of
from plab.recipes.base import Candidate, Reply, Visit, status_of
from plab.workspace import byte_range, parse_project

# Requests for the sample apps. This file stays outside the apps, so no lab contains it.
LOOKUPS = Path(__file__).parents[3] / "sample_apps" / "lookups.json"


class RawSqlQuery:
    id = "raw-sql-query"
    title = "Query built from raw text"
    level = "medium"
    needs_sample = True  # only there does PatchLab know which records exist
    owasp = "A05:2025 Injection (CWE-89)"
    briefing = (
        "A tester typed some odd punctuation into a search and got a record that does not match it."
    )
    hints = (
        "Follow the text that a visitor types until it is used. "
        'The problem is somewhere in "{area}".',
        "Compare how {file} and the rest of the app hand a visitor's text to the database. "
        "One place is different.",
        "A database cannot tell your query from a visitor's text once they are one string. "
        "Ask how to send them separately.",
    )
    lesson = (
        "The route put the visitor's text inside the query. A quote ended the text early, and the "
        "database ran the rest as part of the query."
    )
    prevention = (
        'Always pass values as parameters, for example db.execute("... WHERE name = ?", (name,)). '
        "Refusing or doubling quotes is easy to get wrong, and refusing them also blocks real "
        "names. Add a test with a name that contains an apostrophe."
    )
    open_message = "The app works, but text from a visitor can still change what a search does."
    broken_message = (
        "The app starts, but a search for an ordinary name no longer works. Names can contain an "
        "apostrophe."
    )
    real_problem = (
        "In {file}, the route function {function} seems to treat text from a visitor as part of a "
        "database query."
    )

    def find(self, root: Path) -> list[Candidate]:
        return [
            Candidate(file, function.name, "get", function.lineno, "parameter", query.name)
            for file, tree in parse_project(root)
            for function in functions_in(tree)
            if (query := _find_query(function, (root / file).read_bytes()))
        ]

    def plant(self, source: bytes, candidate: Candidate) -> bytes:
        try:
            for function in functions_in(ast.parse(source)):
                if (function.name, function.lineno) == (candidate.function, candidate.line):
                    if query := _find_query(function, source):
                        planted = _insert_text(source, query)
                        ast.parse(planted)
                        return planted
        except (SyntaxError, ValueError):
            pass
        raise LabError("planting_failed", "The bug could not be planted in this place.")

    def visits(self, candidate: Candidate, sample: str) -> tuple[Visit, ...]:
        """A plain name without a login, then a plain name, an apostrophe and two attacks."""
        known = json.loads(LOOKUPS.read_text(encoding="utf-8")).get(sample, {})
        if candidate.function not in known:
            return ()
        lookup = known[candidate.function]
        plain = lookup["plain"]
        # The second attack joins two texts, so refusing a keyword such as OR does not stop it.
        attacks = "x' OR '1'='1", f"{plain[0]}' || '{plain[1:]}"

        def visit(name: str, headers: dict[str, str]) -> Visit:
            return Visit(headers, f"{lookup['path']}?{urlencode({'name': name})}")

        names = (plain, lookup["apostrophe"], *attacks)
        return visit(plain, {}), *(visit(name, lookup["headers"]) for name in names)

    def is_safe(self, replies: tuple[Reply, ...]) -> bool:
        without_login, _, _, *attacks = map(status_of, replies)
        return without_login in (401, 403) and all(s in (400, 404, 422) for s in attacks)

    def is_open(self, replies: tuple[Reply, ...]) -> bool:
        without_login, _, _, *attacks = map(status_of, replies)
        return any(200 <= status < 300 for status in (without_login, *attacks))

    def still_works(self, replies: tuple[Reply, ...]) -> bool:
        _, plain, apostrophe, *attacks = map(status_of, replies)
        # The bug itself breaks names with an apostrophe. Only a fix can be blamed for that.
        attacked = any(200 <= status < 300 for status in attacks)
        return plain == 200 and (apostrophe == 200 or attacked)


@dataclass(frozen=True)
class _Query:
    """A call such as db.execute("... WHERE name = ?", (name,))."""

    text: ast.Constant
    values: ast.Tuple
    index: int  # which value is the visitor's text
    name: str


def _find_query(function: FunctionNode, source: bytes) -> _Query | None:
    """The only query of a GET route, if one of its values is a text parameter of the route."""
    nodes = list(ast.walk(function))
    calls = [n for n in nodes if isinstance(n, ast.Call) and last_name(n.func) == "execute"]
    if get_route(function) is None or len(calls) != 1 or len(calls[0].args) != 2:
        return None
    text, values = calls[0].args
    if not isinstance(values, ast.Tuple) or values.lineno != values.end_lineno:
        return None
    changed = {n.id for n in nodes if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    texts = {a.arg for a, _ in parameters_of(function) if last_name(a.annotation) == "str"}
    found = [
        i for i, value in enumerate(values.elts)
        if isinstance(value, ast.Name) and value.id in texts - changed
    ]
    if len(found) != 1 or _placeholders(source, text) != len(values.elts):
        return None
    return _Query(text, values, found[0], values.elts[found[0]].id)


def _placeholders(source: bytes, text: ast.expr) -> int | None:
    """How many ? the query has, or None if it cannot become an f-string without other changes."""
    if not (isinstance(text, ast.Constant) and isinstance(text.value, str)):
        return None
    start, end = byte_range(source, text)
    literal = re.fullmatch(rb'("""|")([^"\\{}]*)\1', source[start:end])
    if literal is None or b"?" in b"".join(re.findall(rb"'[^']*'", literal[2])):
        return None
    return literal[2].count(b"?")


def _insert_text(source: bytes, query: _Query) -> bytes:
    text_start, text_end = byte_range(source, query.text)
    values_start, values_end = byte_range(source, query.values)
    parts = source[text_start:text_end].split(b"?")
    before, after = b"?".join(parts[:query.index + 1]), b"?".join(parts[query.index + 1:])
    call = b"f" + before + b"'{" + query.name.encode() + b"}'" + after

    values = [source[slice(*byte_range(source, value))] for value in query.values.elts]
    del values[query.index]
    if values:
        items = b", ".join(values) + (b"," if len(values) == 1 else b"")
        call += source[text_end:values_start] + b"(" + items + b")"
    return source[:text_start] + call + source[values_end:]
