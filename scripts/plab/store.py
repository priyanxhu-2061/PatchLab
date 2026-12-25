"""Lab state and answers on disk, under ~/.patchlab/."""

import json
import os
import re
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path

from plab.errors import LabError
from plab.recipes.base import Candidate


@dataclass
class LabState:
    lab_id: str
    project: str
    folder: str
    python: str
    recipe_id: str
    level: str
    status: str  # active, passed, needs_review, given_up
    hints_used: int
    has_project_tests: bool
    disguised: bool
    sample: str = ""  # name of the sample app; empty for the user's own project


@dataclass
class Answer:
    candidate: Candidate
    original: str  # source of the route before planting
    planted: str
    routes: list[list[str]]
    path: str  # of the planted route

    @property
    def original_routes(self) -> set[tuple[str, str]]:
        return {tuple(route) for route in self.routes}


def home() -> Path:
    return Path(os.environ.get("PATCHLAB_HOME") or Path.home() / ".patchlab").absolute()


def lab_folder(lab_id: str) -> Path:
    return home() / "labs" / lab_id


def answer_folder(lab_id: str) -> Path:
    return home() / "answers" / lab_id


def _state_file(lab_id: str) -> Path:
    return home() / "state" / f"{lab_id}.json"


def _lab_numbers() -> list[int]:
    names = [p.stem for part in ("labs", "answers", "state") for p in (home() / part).glob("lab-*")]
    return sorted(int(m[1]) for name in names if (m := re.fullmatch(r"lab-(\d+)", name)))


def new_lab() -> str:
    """Reserve the next lab number by creating its folder."""
    lab_id = f"lab-{max(_lab_numbers(), default=0) + 1}"
    lab_folder(lab_id).mkdir(parents=True)
    return lab_id


def delete_lab(lab_id: str) -> None:
    shutil.rmtree(lab_folder(lab_id), ignore_errors=True)
    shutil.rmtree(answer_folder(lab_id), ignore_errors=True)
    _state_file(lab_id).unlink(missing_ok=True)


def _write_json(file: Path, data: dict) -> None:
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(data, indent=2), encoding="utf-8")


def save_state(state: LabState) -> None:
    _write_json(_state_file(state.lab_id), asdict(state))


def save_answer(lab_id: str, answer: Answer) -> None:
    _write_json(answer_folder(lab_id) / "answer.json", asdict(answer))


def load_answer(lab_id: str) -> Answer:
    data = json.loads((answer_folder(lab_id) / "answer.json").read_text(encoding="utf-8"))
    return Answer(**{**data, "candidate": Candidate(**data["candidate"])})


def latest_lab(lab_id: str | None = None) -> LabState:
    """The named lab, or the newest one."""
    if lab_id is None:
        saved = [f"lab-{n}" for n in _lab_numbers() if _state_file(f"lab-{n}").is_file()]
        lab_id = saved[-1] if saved else ""
    if not re.fullmatch(r"lab-\d+", lab_id) or not _state_file(lab_id).is_file():
        raise LabError("no_lab", "No such lab was found. Start one with /patchlab:start.")
    return LabState(**json.loads(_state_file(lab_id).read_text(encoding="utf-8")))
