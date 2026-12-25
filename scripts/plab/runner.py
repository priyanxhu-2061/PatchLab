"""Run project code with dummy settings: probe one route, or run the project's own tests."""

import ast
import json
import os
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path

from plab.errors import LabError
from plab.recipes.base import Candidate
from plab.workspace import is_test_file, parse_project, project_files

PROBE = Path(__file__).parent.parent / "probe.py"
MARKER = "PATCHLAB_RESULT"
TIMEOUT = 120
OUTPUT_LINES = 40
KEPT_VARIABLES = ("PATH", "SYSTEMROOT", "TEMP", "TMP", "LANG")
DUMMY_SECRET = "patchlab-dummy-secret-not-for-real-use"


@dataclass(frozen=True)
class ProbeResult:
    statuses: tuple[int, int]  # no token, invalid token; 0 if the route was not found
    routes: frozenset[tuple[str, str]]  # (method, path) from OpenAPI
    path: str  # of the probed route; empty if it was not found

    @property
    def protected(self) -> bool:
        return all(status in (401, 403) for status in self.statuses)


@dataclass(frozen=True)
class TestResult:
    __test__ = False  # not a pytest class

    state: str  # "passed", "failed" or "none"
    output: str  # last 40 lines


def find_python(project: Path, override: Path | None) -> Path:
    places = [override] if override else [
        project / folder / python
        for folder in (".venv", "venv")
        for python in ("bin/python", "Scripts/python.exe")
    ]
    for place in places:
        if place.is_file():
            return place.absolute()  # resolving the link would leave the environment
    raise LabError(
        "no_environment",
        "No Python environment was found for this project. Create a .venv folder in the project "
        "and install its requirements, or give the path to its Python with --python.",
    )


def find_app(root: Path) -> tuple[str, str]:
    """The module and variable that hold the FastAPI app, such as ("app.main", "app")."""
    apps = []
    for file, tree in parse_project(root):
        for node in tree.body:
            if not isinstance(node, (ast.Assign, ast.AnnAssign)) or not _is_fastapi(node.value):
                continue
            target = node.targets[0] if isinstance(node, ast.Assign) else node.target
            if isinstance(target, ast.Name):
                parts = Path(file).with_suffix("").parts
                parts = parts[1:] if parts[0] == "src" and len(parts) > 1 else parts
                parts = parts[:-1] if parts[-1] == "__init__" else parts
                apps.append((parts[-1:] != ("main",), len(parts), ".".join(parts), target.id))
    if not apps:
        raise LabError(
            "app_not_found",
            "No FastAPI app was found. PatchLab looks for a line such as app = FastAPI() "
            "outside any function.",
        )
    return min(apps)[2:]


def _is_fastapi(node: ast.expr | None) -> bool:
    return isinstance(node, ast.Call) and "FastAPI" in (
        getattr(node.func, "id", None), getattr(node.func, "attr", None)
    )


def safe_env(root: Path, scratch: Path) -> dict[str, str]:
    """Environment variables for project code, without any of the user's own secrets."""
    return {
        **_read_env_example(root / ".env.example"),
        **{name: os.environ[name] for name in KEPT_VARIABLES if name in os.environ},
        "HOME": str(scratch),
        "USERPROFILE": str(scratch),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONIOENCODING": "utf-8",
        "PYTHONPATH": os.pathsep.join([str(root), str(root / "src")]),
        "DATABASE_URL": f"sqlite:///{(scratch / 'patchlab.db').as_posix()}",
        "SECRET_KEY": DUMMY_SECRET,
        "JWT_SECRET_KEY": DUMMY_SECRET,
    }


def _read_env_example(file: Path) -> dict[str, str]:
    values = {}
    if file.is_file():
        for line in file.read_text(encoding="utf-8", errors="replace").splitlines():
            name, equals, value = line.strip().removeprefix("export ").partition("=")
            if not equals or name.startswith("#") or not name.strip():
                continue
            try:
                value = " ".join(shlex.split(value, comments=True, posix=True))
            except ValueError:  # an unmatched quote
                value = value.strip()
            values[name.strip()] = value.replace("\0", "")
    return values


def _run(command: list[str], root: Path, scratch: Path, stdin: str = "") -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            command, cwd=root, env=safe_env(root, scratch), input=stdin, timeout=TIMEOUT,
            capture_output=True, encoding="utf-8", errors="replace",
        )
    except subprocess.TimeoutExpired as error:
        raise LabError(
            "timed_out", f"The project did not finish within {TIMEOUT} seconds."
        ) from error
    except OSError as error:
        raise LabError(
            "no_environment", f"The project's Python could not run: {error.strerror}."
        ) from error


def _tail(text: str) -> str:
    return "\n".join(text.strip().splitlines()[-OUTPUT_LINES:])


def probe(
    python: Path, root: Path, candidate: Candidate, scratch: Path, path: str = ""
) -> ProbeResult:
    """Call the candidate's route, found by its path if that is known, else by function name."""
    module, attribute = find_app(root)
    request = {
        "root": str(root), "module": module, "attribute": attribute,
        "file": candidate.file, "function": candidate.function, "method": candidate.method,
        "path": path,
    }
    process = _run([str(python), str(PROBE)], root, scratch, json.dumps(request))
    # The project may print anything, so only the line after the last marker counts.
    lines = process.stdout.splitlines()
    if MARKER not in lines[:-1]:
        raise LabError(
            "app_does_not_start", f"The app stopped early. {_tail(process.stderr)}".strip()
        )
    result = json.loads(lines[len(lines) - lines[::-1].index(MARKER)])
    if "code" in result:
        raise LabError(result["code"], result["message"])
    return ProbeResult(tuple(result["statuses"]), frozenset(map(tuple, result["routes"])), result["path"])


def run_project_tests(python: Path, root: Path, scratch: Path) -> TestResult:
    if not any(is_test_file(file) for file in project_files(root)):
        return TestResult("none", "")
    process = _run(
        [str(python), "-m", "pytest", "-q", "-p", "no:cacheprovider"], root, scratch
    )
    if process.returncode == 5 or "No module named pytest" in process.stderr:
        return TestResult("none", "")
    state = "passed" if process.returncode == 0 else "failed"
    return TestResult(state, _tail(process.stdout + process.stderr))
