from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class Candidate:
    """A place in the project where a recipe can plant its bug."""

    file: str  # POSIX path relative to the project
    function: str
    method: str  # "get" or "patch"
    line: int
    form: str  # how the check is written; each recipe has its own names
    check: str  # what the bug is about, such as the login function; depends on the recipe


@dataclass(frozen=True)
class Visit:
    """One request that helps to decide whether a route is safe."""

    headers: dict[str, str]
    url: str = ""  # empty: the route's own path, with 1 for every parameter
    words: tuple[str, ...] = ()  # to look for in the answer
    method: str = ""  # empty: the route's own method
    body: dict | None = None  # sent as JSON


@dataclass(frozen=True)
class Reply:
    """What the route answered to one visit. The text of the answer is never kept."""

    status: int  # 0 if the route was not found
    found: bool = False  # whether one of the words was in the body or a header


def status_of(reply: Reply) -> int:
    return reply.status


class Recipe(Protocol):
    id: str
    title: str
    level: str  # easy, medium or hard
    needs_sample: bool  # whether labs are only possible in the sample apps
    owasp: str
    briefing: str
    hints: tuple[str, str, str]  # may use {area} and {file}
    lesson: str
    prevention: str
    open_message: str  # what check says while the hole is open
    broken_message: str  # what check says when still_works is false
    real_problem: str  # for an original that is already open; may use {file} and {function}

    def find(self, root: Path) -> list[Candidate]: ...

    def plant(self, source: bytes, candidate: Candidate) -> bytes: ...

    def visits(self, candidate: Candidate, sample: str) -> tuple[Visit, ...]:
        """The requests to send, in order. `sample` is the sample app's name, or empty."""

    # The rest judge the replies to those visits.

    def is_safe(self, replies: tuple[Reply, ...]) -> bool: ...

    def is_open(self, replies: tuple[Reply, ...]) -> bool: ...

    def still_works(self, replies: tuple[Reply, ...]) -> bool:
        """Whether real users can still get in."""
