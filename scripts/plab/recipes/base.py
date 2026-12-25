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
    form: str  # "decorator" or "parameter"
    check: str  # the login function that protects the route


class Recipe(Protocol):
    id: str
    title: str
    level: str
    owasp: str
    briefing: str
    hints: tuple[str, str, str]  # may use {area} and {file}
    lesson: str
    prevention: str

    def find(self, root: Path) -> list[Candidate]: ...

    def plant(self, source: bytes, candidate: Candidate) -> bytes: ...
