from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class Candidate:
    """A place in the project where a recipe can plant its bug."""

    file: str  # POSIX path relative to the project
    function: str
    method: str  # "get"
    line: int
    form: str  # how the check is written; each recipe has its own names
    check: str  # the login function, or the parameter that holds a visitor's text


@dataclass(frozen=True)
class Visit:
    """One request that helps to decide whether a route is safe."""

    headers: dict[str, str]
    url: str = ""  # empty: the route's own path, with 1 for every parameter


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
        """The requests to send. `sample` is the sample app's name, or empty."""

    # The rest judge the status codes of those visits.

    def is_safe(self, statuses: tuple[int, ...]) -> bool: ...

    def is_open(self, statuses: tuple[int, ...]) -> bool: ...

    def still_works(self, statuses: tuple[int, ...]) -> bool:
        """Whether real users can still get in."""
