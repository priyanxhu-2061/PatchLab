"""Create labs, give hints, grade fixes and explain the answer."""

import ast
import difflib
import random
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from plab import store
from plab.disguise import disguise
from plab.errors import LabError
from plab.recipes import RECIPES
from plab.recipes.base import Candidate, Recipe
from plab.runner import ProbeResult, TestResult, find_python, probe, run_project_tests
from plab.store import Answer, LabState
from plab.workspace import copy_project, fingerprint, project_files, scan_for_remote_databases

SAMPLES = Path(__file__).parents[2] / "sample_apps"
SAMPLE_APPS = {name: SAMPLES / name for name in ("shop", "clinic", "school")}
LEVELS = list(dict.fromkeys(recipe.level for recipe in RECIPES.values()))
DEFAULT_LEVEL = "easy"
MAX_TRIES = 5
WARNING = "This lab contains a deliberate bug. Do not deploy it."
COACHING = "Coach the user. Do not find, name or fix the planted bug for them."


class Rejected(Exception):
    """This place cannot be used for a lab. The first argument is a short reason."""


@dataclass
class Verifier:
    """Plants bugs in a clean copy and checks that each one makes a valid lab."""

    root: Path
    python: Path
    scratch: Path
    sample: str = ""
    clean_tests: TestResult | None = None  # from the clean copy, once it has run
    use_disguise: bool = False
    disguised: bool | None = None  # None until the first clean check is done

    def verify(self, recipe: Recipe, candidate: Candidate) -> Answer:
        """Check the clean, planted and restored copy. The copy ends up restored."""
        clean = self._probe(recipe, candidate)
        if recipe.is_open(clean.statuses):
            problem = recipe.real_problem.format(file=candidate.file, function=candidate.function)
            raise LabError(
                "original_unprotected",
                f"Your own project has a real problem. {problem} PatchLab did not create this lab.",
            )
        if not any(clean.statuses):
            raise Rejected("route_not_found")
        if not (recipe.is_safe(clean.statuses) and recipe.still_works(clean.statuses)):
            raise Rejected("clean_not_protected")
        if self.clean_tests is None:
            self.clean_tests = self._run_tests()
        if self.clean_tests.state == "failed":
            raise LabError(
                "project_tests_fail",
                "The project's own tests fail before any bug is planted, so a fix could not be "
                f"graded. Last output:\n{self.clean_tests.output}",
            )

        if self.use_disguise and self.disguised is None:
            self.disguised = self._disguise(recipe, candidate)

        file = self.root / candidate.file
        source = file.read_bytes()
        try:
            planted = recipe.plant(source, candidate)
            file.write_bytes(planted)
            self._expect(recipe, candidate, safe=False, failure="planted_still_protected")
        except LabError as error:  # for example planting_failed or app_does_not_start
            raise Rejected(error.code) from error
        finally:
            file.write_bytes(source)
        self._expect(recipe, candidate, safe=True, failure="restored_not_protected")
        return Answer(
            candidate, *_route_sources(source, planted, candidate),
            sorted(map(list, clean.routes)), clean.path,
        )

    def _disguise(self, recipe: Recipe, candidate: Candidate) -> bool:
        """Rename variables in the clean copy. Undo it if the app no longer works the same."""
        before = {file: file.read_bytes() for file in project_files(self.root)}
        # Renaming never moves a line, so the candidates that were found stay correct.
        if not disguise(self.root, seed=random.randrange(2**32)):
            return False
        try:
            self._expect(recipe, candidate, safe=True, failure="disguise_broke_app")
        except (Rejected, LabError):
            for file, source in before.items():
                if file.read_bytes() != source:
                    file.write_bytes(source)
            return False
        return True

    def _expect(self, recipe: Recipe, candidate: Candidate, safe: bool, failure: str) -> None:
        statuses = self._probe(recipe, candidate).statuses
        if recipe.is_safe(statuses) is not safe or not recipe.still_works(statuses):
            raise Rejected(failure)
        if self._run_tests().state != self.clean_tests.state:
            raise Rejected("project_tests_catch_bug" if not safe else "restored_tests_differ")

    def _probe(self, recipe: Recipe, candidate: Candidate) -> ProbeResult:
        visits = recipe.visits(candidate, self.sample)
        return probe(self.python, self.root, candidate, self.scratch, visits)

    def _run_tests(self) -> TestResult:
        return run_project_tests(self.python, self.root, self.scratch)


def _route_sources(source: bytes, planted: bytes, candidate: Candidate) -> tuple[str, str]:
    """The route function before and after planting. Planting never adds or removes functions."""
    def functions(code: bytes) -> list:
        nodes = ast.walk(ast.parse(code))
        return [n for n in nodes if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]

    def text(code: bytes, node) -> str:
        first = min([node.lineno, *(d.lineno for d in node.decorator_list)])
        return b"".join(code.splitlines(keepends=True)[first - 1:node.end_lineno]).decode()

    before = functions(source)
    index = next(
        i for i, f in enumerate(before)
        if (f.name, f.lineno) == (candidate.function, candidate.line)
    )
    return text(source, before[index]), text(planted, functions(planted)[index])


def sample_name(project: Path) -> str:
    """The name of a bundled sample app, or nothing for the user's own project."""
    names = (name for name, path in SAMPLE_APPS.items() if path.resolve() == project.resolve())
    return next(names, "")


def check_project(project: Path) -> Path:
    if not project.is_dir():
        raise LabError("project_not_found", f"There is no folder at {project}.")
    project = project.resolve()
    if store.home().resolve().is_relative_to(project):
        raise LabError(
            "project_contains_labs",
            "This folder contains PatchLab's own lab folder. Choose the project folder itself.",
        )
    return project


def _choose_recipes(recipe_id: str | None, level: str | None, sample: str) -> list[Recipe]:
    if recipe_id is not None and recipe_id not in RECIPES:
        raise LabError("unknown_recipe", f"Unknown recipe. Choose one of: {', '.join(RECIPES)}.")
    if recipe_id and level and RECIPES[recipe_id].level != level:
        raise LabError("bad_arguments", f"The recipe {recipe_id} does not have the level {level}.")
    recipes = [
        recipe for recipe in RECIPES.values()
        if (recipe.id == recipe_id if recipe_id else recipe.level == (level or DEFAULT_LEVEL))
    ]
    if not sample and all(recipe.needs_sample for recipe in recipes):
        raise LabError(
            "level_needs_sample",
            f"Labs at the level {recipes[0].level} work only in the sample apps, because PatchLab "
            "needs two known users and their records. Choose shop, clinic or school, or use the "
            "level easy for your own project.",
        )
    return [recipe for recipe in recipes if sample or not recipe.needs_sample]


def _candidates(root: Path, recipes: list[Recipe]) -> list[tuple[Recipe, Candidate]]:
    found = [(recipe, candidate) for recipe in recipes for candidate in recipe.find(root)]
    if not found:
        raise LabError(
            "no_matching_code",
            "PatchLab found no GET route with a login check that it knows how to remove. "
            "You can use a sample app instead.",
        )
    return found


@contextmanager
def _guarded(project: Path) -> Iterator[Path]:
    """Refuse unsafe projects, provide a scratch folder, and check the original afterwards."""
    before = fingerprint(project)
    scan_for_remote_databases(project)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as scratch:
        yield Path(scratch)
    if fingerprint(project) != before:
        raise LabError(
            "original_changed",
            "Files in your original project changed while PatchLab was working, so nothing was "
            "kept. If you were not editing the project yourself, check its recent changes: its "
            "own code or tests may write outside the copy.",
        )


def create_lab(
    project: Path, python: Path | None, recipe_id: str | None = None, level: str | None = None
) -> LabState:
    project = check_project(project)
    recipes = _choose_recipes(recipe_id, level, sample_name(project))
    python = find_python(project, python)
    lab_id = None
    try:
        with _guarded(project) as scratch:
            lab_id = store.new_lab()
            return _build(lab_id, project, python, recipes, scratch)
    except BaseException:
        if lab_id:
            store.delete_lab(lab_id)
        raise


def trial(projects: list[Path], python: Path | None = None) -> list[dict]:
    """Test every matching route of each project. Keeps no labs and stops at no failure."""
    return [_try_project(project, python) for project in projects]


def _try_project(project: Path, python: Path | None) -> dict:
    valid, rejected = 0, Counter()
    result = {"project": project.absolute().name, "candidates": 0}
    error, error_message = None, None
    try:
        project = check_project(project)
        python = find_python(project, python)
        with _guarded(project) as scratch:
            root = scratch / "copy"
            copy_project(project, root)
            sample = sample_name(project)
            candidates = _candidates(
                root, [recipe for recipe in RECIPES.values() if sample or not recipe.needs_sample]
            )
            result["candidates"] = len(candidates)
            verifier = Verifier(root, python, scratch, sample)
            for recipe, candidate in candidates:
                try:
                    verifier.verify(recipe, candidate)
                    valid += 1
                except Rejected as reason:
                    rejected[reason.args[0]] += 1
                except LabError as problem:
                    if problem.code != "original_unprotected":
                        raise
                    rejected[problem.code] += 1
    except LabError as problem:
        error, error_message = problem.code, problem.message
    except Exception as problem:
        error, error_message = "internal_error", type(problem).__name__
    return {
        **result, "valid": valid, "rejected": dict(rejected),
        "error": error, "error_message": error_message,
    }


def _build(
    lab_id: str, project: Path, python: Path, recipes: list[Recipe], scratch: Path
) -> LabState:
    root = store.lab_folder(lab_id)
    copy_project(project, root)
    candidates = _candidates(root, recipes)
    random.shuffle(candidates)
    sample = sample_name(project)
    verifier = Verifier(root, python, scratch, sample, use_disguise=True)
    for recipe, candidate in candidates[:MAX_TRIES]:
        try:
            answer = verifier.verify(recipe, candidate)
            break
        except Rejected:
            continue
    else:
        raise LabError(
            "no_valid_lab",
            "PatchLab tried the matching routes, but none made a fair lab. This happens when the "
            "project's own tests already catch the bug, or when the routes do not answer 401 or "
            "403 to visitors. You can use a sample app instead.",
        )

    file = root / candidate.file
    file.write_bytes(recipe.plant(file.read_bytes(), candidate))
    _save_planted_files(root, store.answer_folder(lab_id) / "planted")
    store.save_answer(lab_id, answer)
    _write_notices(root)
    state = LabState(
        lab_id=lab_id, project=str(project), folder=str(root), python=str(python),
        recipe_id=recipe.id, level=recipe.level, status="active", hints_used=0,
        has_project_tests=verifier.clean_tests.state != "none",
        disguised=verifier.disguised, sample=sample,
    )
    store.save_state(state)
    return state


def _save_planted_files(root: Path, dest: Path) -> None:
    for file in project_files(root):
        if file.suffix == ".py":
            target = dest / file.relative_to(root)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, target)


def _write_notices(root: Path) -> None:
    (root / "PATCHLAB_LAB.md").write_text(f"# PatchLab lab\n\n{WARNING}\n", encoding="utf-8")
    with (root / "CLAUDE.md").open("a", encoding="utf-8") as guide:
        guide.write(f"\n## PatchLab\n\n{WARNING}\n{COACHING}\n")


def hint(lab_id: str | None = None) -> dict:
    state = store.latest_lab(lab_id)
    hints = RECIPES[state.recipe_id].hints
    state.hints_used = min(state.hints_used + 1, len(hints))
    store.save_state(state)
    file = Path(store.load_answer(state.lab_id).candidate.file)
    text = hints[state.hints_used - 1].format(
        area=file.parent.name or Path(state.project).name, file=file.as_posix()
    )
    return {"ok": True, "number": state.hints_used, "of": len(hints), "hint": text}


def check(lab_id: str | None = None) -> dict:
    """Grade the student's files without changing them."""
    state = store.latest_lab(lab_id)
    answer = store.load_answer(state.lab_id)
    verdict, message = _grade(state, answer)
    if state.status != "given_up":
        state.status = verdict if verdict in ("passed", "needs_review") else "active"
        store.save_state(state)
    return {
        "ok": True, "verdict": verdict, "app_message": message, "changes": _changes(state),
    }


def _grade(state: LabState, answer: Answer) -> tuple[str, str]:
    root, python, recipe = Path(state.folder), Path(state.python), RECIPES[state.recipe_id]
    visits = recipe.visits(answer.candidate, state.sample)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as scratch:
        try:
            result = probe(python, root, answer.candidate, Path(scratch), visits, answer.path)
            tests = run_project_tests(python, root, Path(scratch))
        except LabError as error:
            if error.code not in ("app_does_not_start", "app_not_found", "timed_out"):
                raise
            # An error message can quote the student's code, which may name the planted route.
            names = (answer.candidate.function, answer.path, Path(answer.candidate.file).name)
            if any(name in error.message for name in names):
                return "app_broken", "The app does not start. Run it to see the error."
            return "app_broken", error.message
    if not answer.original_routes <= result.routes:
        return "app_broken", "The app starts, but a route that it had before is gone."
    if tests.state == "failed":
        return "app_broken", (
            "The app starts, but its own tests fail. Run them in the lab folder to see which."
        )
    if tests.state == "none" and state.has_project_tests:
        return "app_broken", "The app starts, but its own tests can no longer be found."
    if not recipe.still_works(result.statuses):
        return "app_broken", "The app starts, but a user can no longer open their own record."
    if not recipe.is_safe(result.statuses):
        return "not_fixed", recipe.open_message
    if tests.state == "none":
        return "needs_review", (
            "The hole is closed. The project has no tests of its own, so check that real users "
            "can still get in."
        )
    return "passed", "The hole is closed and the app's own tests pass."


def _changes(state: LabState) -> str:
    """What the student changed since the bug was planted."""
    def read(root: Path) -> dict[str, list[str]]:
        return {
            file.relative_to(root).as_posix():
                file.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
            for file in project_files(root) if file.suffix == ".py"
        }

    before = read(store.answer_folder(state.lab_id) / "planted")
    after = read(Path(state.folder))
    lines = [
        line if line.endswith("\n") else line + "\n"
        for file in sorted(before.keys() | after.keys())
        for line in difflib.unified_diff(
            before.get(file, []), after.get(file, []), f"planted/{file}", f"yours/{file}"
        )
    ]
    return "".join(lines)


def review(lab_id: str | None = None, give_up: bool = False) -> dict:
    state = store.latest_lab(lab_id)
    if state.status == "active":
        if not give_up:
            raise LabError(
                "lab_not_finished",
                "This lab is not finished. Run check after your fix, or give up to see the answer.",
            )
        state.status = "given_up"
        store.save_state(state)
    recipe, answer = RECIPES[state.recipe_id], store.load_answer(state.lab_id)
    return {
        "ok": True, "status": state.status, "title": recipe.title, "owasp": recipe.owasp,
        "file": answer.candidate.file, "function": answer.candidate.function,
        "original": answer.original, "planted": answer.planted, "changes": _changes(state),
        "lesson": recipe.lesson, "prevention": recipe.prevention,
    }


def choose_sample() -> Path:
    """A random sample app, but not the one from the newest lab."""
    try:
        previous = Path(store.latest_lab().project).name
    except LabError:
        previous = None
    return random.choice([path for name, path in SAMPLE_APPS.items() if name != previous])


def sample_python(setup: bool) -> Path:
    """The Python environment for the sample apps. Creates it only when setup is true."""
    folder = store.home() / "venv"
    ready = folder / "patchlab-ready"
    if not ready.is_file():
        if not setup:
            raise LabError(
                "sample_setup_needed",
                "The sample apps need their own Python environment. Setting it up downloads "
                f"FastAPI, httpx and pytest into {folder}. Run start --sample --setup to agree.",
            )
        shutil.rmtree(folder, ignore_errors=True)
        _setup([sys.executable, "-m", "venv", str(folder)])
        _setup([
            str(_venv_python(folder)), "-m", "pip", "install", "-q",
            "--disable-pip-version-check", "-r", str(SAMPLES / "requirements.txt"),
        ])
        ready.touch()
    return _venv_python(folder)


def _venv_python(folder: Path) -> Path:
    windows = folder / "Scripts" / "python.exe"
    return windows if windows.is_file() else folder / "bin" / "python"


def _setup(command: list[str]) -> None:
    process = subprocess.run(command, capture_output=True, encoding="utf-8", errors="replace")
    if process.returncode:
        reason = "\n".join((process.stdout + process.stderr).strip().splitlines()[-10:])
        raise LabError("sample_setup_failed", f"The sample apps could not be set up. {reason}")
