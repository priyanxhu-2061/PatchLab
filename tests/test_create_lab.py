import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import PYTHON, SAMPLE_APP

from plab import lab, store
from plab.errors import LabError
from plab.lab import SAMPLE_APPS, create_lab
from plab.recipes import RECIPES
from plab.runner import probe
from plab.workspace import fingerprint

SCRIPT = SAMPLE_APP.parents[1] / "scripts/patchlab.py"
WARNING = "This lab contains a deliberate bug. Do not deploy it."


def command(*args, **env):
    process = subprocess.run(
        [sys.executable, str(SCRIPT), *map(str, args)],
        capture_output=True, text=True, env={**os.environ, **env},
    )
    return process.returncode, json.loads(process.stdout)


def failure_code(*args):
    with pytest.raises(LabError) as e:
        create_lab(*args)
    return e.value


def files_in(home):
    return [p for p in home.rglob("*") if p.is_file()] if home.exists() else []


def test_creates_valid_lab(sample, scratch):
    before = fingerprint(sample)
    state = create_lab(sample, PYTHON, None)
    answer = store.load_answer(state.lab_id)
    assert (state.status, state.level, state.hints_used) == ("active", "easy", 0)
    assert state.has_project_tests is True
    recipe = RECIPES[state.recipe_id]
    visits = recipe.visits(answer.candidate, state.sample)
    planted = probe(PYTHON, Path(state.folder), answer.candidate, scratch, visits)
    original = probe(PYTHON, sample, answer.candidate, scratch, visits)
    assert not recipe.is_safe(planted.replies) and recipe.is_safe(original.replies)
    assert fingerprint(sample) == before


def test_saves_answer(sample, home):
    state = create_lab(sample, PYTHON, "missing-login-check")
    answer = store.load_answer(state.lab_id)
    assert "dependencies=[Depends(" in answer.original
    assert "dependencies" not in answer.planted
    assert f"def {answer.candidate.function}(" in answer.planted
    assert ["get", "/health"] in answer.routes
    saved = home / "answers" / state.lab_id / "planted" / answer.candidate.file
    assert saved.read_bytes() == (Path(state.folder) / answer.candidate.file).read_bytes()
    assert store.latest_lab() == state


def test_start_output_hides_answer(sample):
    code, output = command("start", "--project", sample, "--python", PYTHON)
    assert code == 0
    assert set(output) == {"ok", "app", "lab_id", "level", "briefing", "folder", "has_project_tests"}
    answer = store.load_answer(output["lab_id"])
    text = json.dumps(output)
    for secret in [answer.candidate.function, answer.candidate.file, "Depends", "/reports", "/admin"]:
        assert secret not in text


def test_well_tested_route_is_skipped(sample):
    (sample / "tests/test_login.py").write_text(
        "import pytest\nfrom fastapi.testclient import TestClient\nfrom app.main import app\n"
        "@pytest.mark.parametrize('path', ['/reports/summary', '/reports/export', '/reports/top-items'])\n"
        "def test_login(path):\n    assert TestClient(app).get(path).status_code == 401\n"
    )
    state = create_lab(sample, PYTHON, None)
    assert store.load_answer(state.lab_id).candidate.function == "read_audit_log"


def test_no_candidates(tmp_path, home):
    project = tmp_path / "plain"
    project.mkdir()
    (project / "main.py").write_text("from fastapi import FastAPI\napp = FastAPI()\n")
    assert failure_code(project, PYTHON, None).code == "no_matching_code"
    assert files_in(home) == []
    assert not (home / "labs/lab-1").exists()


def test_failure_removes_only_new_lab(sample, tmp_path, home):
    state = create_lab(sample, PYTHON, None)
    before = set(files_in(home))
    empty = tmp_path / "empty"
    empty.mkdir()
    failure_code(empty, PYTHON, None)
    assert set(files_in(home)) == before
    assert Path(state.folder).is_dir()
    assert create_lab(sample, PYTHON, None).lab_id == "lab-2"


def test_open_route_is_reported(sample, home):
    auth = sample / "app/auth.py"
    auth.write_text(
        "from fastapi import HTTPException\n"
        "def require_user():\n    if False:\n        raise HTTPException(401)\n"
        "    return {'name': 'alice', 'role': 'user'}\n"
        "require_admin = require_user\n"
    )
    error = failure_code(sample, PYTHON, None)
    assert error.code == "original_unprotected"
    assert "app/routers/reports.py" in error.message
    assert any(name in error.message for name in ["report_summary", "export_report", "top_items"])
    assert files_in(home) == []


def test_failing_project_tests_are_reported(sample):
    (sample / "tests/test_bad.py").write_text("def test_bad():\n    assert False\n")
    assert failure_code(sample, PYTHON, None).code == "project_tests_fail"


def test_no_valid_lab_when_every_route_is_well_tested(sample, home):
    (sample / "tests/test_login.py").write_text(
        "from fastapi.testclient import TestClient\nfrom app.main import app\n"
        "def test_login():\n"
        "    for path in ['/reports/summary', '/reports/export', '/reports/top-items', '/admin/audit-log']:\n"
        "        assert TestClient(app).get(path).status_code == 401\n"
    )
    assert failure_code(sample, PYTHON, None).code == "no_valid_lab"
    assert files_in(home) == []


def test_changed_original_is_reported(sample, home, monkeypatch):
    real = lab.run_project_tests

    def tests_that_write_to_the_original(*args):
        (sample / "notes.txt").write_text("changed")
        return real(*args)

    monkeypatch.setattr(lab, "run_project_tests", tests_that_write_to_the_original)
    assert failure_code(sample, PYTHON, None).code == "original_changed"
    assert files_in(home) == []


def test_remote_database_stops_before_project_code_runs(sample, tmp_path):
    proof = tmp_path / "ran.txt"
    (sample / "app/db.py").write_text('URL = "postgresql://u:p@db.example.com/app"\n')
    main = sample / "app/main.py"
    main.write_text(main.read_text() + f"\nopen({str(proof)!r}, 'w').close()\n")
    assert failure_code(sample, PYTHON, None).code == "remote_database"
    assert not proof.exists()


def test_unknown_project_and_recipe(sample, tmp_path):
    assert failure_code(tmp_path / "nothing", PYTHON, None).code == "project_not_found"
    assert failure_code(sample, PYTHON, "nothing").code == "unknown_recipe"


def test_project_that_holds_the_labs_is_refused(tmp_path, home):
    assert failure_code(tmp_path, PYTHON, None).code == "project_contains_labs"
    assert not home.exists()


def test_deploy_warning_exists(sample):
    (sample / "CLAUDE.md").write_text("Use tabs.\n")
    folder = Path(create_lab(sample, PYTHON, None).folder)
    assert WARNING in (folder / "PATCHLAB_LAB.md").read_text()
    guide = (folder / "CLAUDE.md").read_text()
    assert guide.startswith("Use tabs.\n") and WARNING in guide
    assert "Coach the user. Do not find, name or fix the planted bug for them." in guide


def test_sample_needs_setup(home):
    code, output = command("start", "--sample")
    assert code == 1 and output["ok"] is False and output["code"] == "sample_setup_needed"
    assert files_in(home) == []


def test_bad_arguments_are_json():
    code, output = command("start")
    assert code == 1 and output["code"] == "bad_arguments"


def test_latest_lab_errors():
    for lab_id in [None, "lab-9", "../../etc"]:
        with pytest.raises(LabError) as e:
            store.latest_lab(lab_id)
        assert e.value.code == "no_lab"


def test_planted_copy_that_does_not_start_is_skipped(sample, monkeypatch):
    """The route table is checked at import, so planting in reports.py breaks the app."""
    main = sample / "app/main.py"
    main.write_text(main.read_text() + (
        "\nfrom pathlib import Path\n"
        "source = Path(reports.__file__).read_text()\n"
        "assert source.count('dependencies=') == 3\n"
    ))
    monkeypatch.setattr(lab.random, "shuffle", lambda items: items.sort(key=lambda i: i[1].file, reverse=True))
    state = create_lab(sample, PYTHON, None)
    assert store.load_answer(state.lab_id).candidate.function == "read_audit_log"


def test_default_level_is_easy():
    for _ in range(2):
        assert command("start", "--sample", "--python", PYTHON)[1]["level"] == "easy"


def test_medium_level():
    code, output = command("start", "--sample", "shop", "--level", "medium", "--python", PYTHON)
    assert code == 0 and output["level"] == "medium"
    answer = store.load_answer("lab-1")
    text = json.dumps(output)
    for secret in [answer.candidate.function, answer.candidate.file, answer.path]:
        assert secret not in text


def test_medium_needs_sample(sample, home):
    for option in [("--level", "medium"), ("--recipe", "missing-owner-check")]:
        code, output = command("start", "--project", sample, *option, "--python", PYTHON)
        assert code == 1 and output["code"] == "level_needs_sample"
    assert files_in(home) == []


def test_level_and_recipe():
    arguments = ["start", "--sample", "shop", "--python", PYTHON, "--recipe", "missing-owner-check"]
    assert command(*arguments, "--level", "easy")[1]["code"] == "bad_arguments"
    assert command(*arguments)[1]["level"] == "medium"
    assert command("start", "--sample", "--level", "extreme")[1]["code"] == "bad_arguments"


def test_hard_level(sample):
    code, output = command("start", "--sample", "clinic", "--level", "hard", "--python", PYTHON)
    assert code == 0 and output["level"] == "hard"
    code, output = command("start", "--project", sample, "--level", "hard", "--python", PYTHON)
    assert code == 1 and output["code"] == "level_needs_sample"


@pytest.mark.parametrize("recipe_id,report", [
    ("missing-owner-check", "A user says they opened a record that belongs to someone else."),
    ("raw-sql-query", "A tester typed some odd punctuation into a search"),
    ("unprotected-field", "A user's page shows a value"),
    ("expired-login", "A user says that an old device still opens their account"),
])
def test_briefing_matches_the_bug(recipe_id, report):
    code, output = command("start", "--sample", "shop", "--recipe", recipe_id, "--python", PYTHON)
    assert code == 0
    assert output["briefing"].startswith(report)


@pytest.mark.parametrize("level,bugs", [
    ("easy", {"missing-login-check", "leaking-error"}),
    ("medium", {"missing-owner-check", "raw-sql-query"}),
    ("hard", {"unprotected-field", "expired-login"}),
])
def test_level_can_choose_either_bug(monkeypatch, level, bugs):
    made = set()
    for wanted in bugs:
        monkeypatch.setattr(
            "random.shuffle", lambda items: items.sort(key=lambda item: item[0].id != wanted)
        )
        made.add(create_lab(SAMPLE_APPS["school"], PYTHON, level=level).recipe_id)
    assert made == bugs


@pytest.mark.parametrize("options", [[], ["--level", "easy"]])
def test_own_project_gets_the_login_bug(sample, options):
    code, output = command("start", "--project", sample, *options, "--python", PYTHON)
    assert code == 0 and "without logging in" in output["briefing"]


def test_leaking_error_needs_sample(sample, home):
    code, output = command(
        "start", "--project", sample, "--recipe", "leaking-error", "--python", PYTHON
    )
    assert code == 1 and output["code"] == "level_needs_sample"
    assert "use the level easy without --recipe" in output["message"]
    assert files_in(home) == []


@pytest.mark.parametrize("recipe_id", [
    "missing-owner-check", "raw-sql-query", "leaking-error", "unprotected-field",
    "expired-login",
])
def test_requests_are_not_in_the_lab(recipe_id):
    state = create_lab(SAMPLE_APPS["shop"], PYTHON, recipe_id)
    folder = Path(state.folder)
    for name in ("visitors.json", "lookups.json", "failures.json", "changes.json", "sessions.json"):
        assert not list(folder.rglob(name))
    outputs = [command("hint")[1] for _ in range(3)] + [command("check")[1]]
    for text in map(json.dumps, outputs):
        for secret in (
            "visitors.json", "lookups", "failures", "/orders/", "/addresses/", "/find", "Baker",
            "2019", "shop-data", "changes.json", "/profile", "/subscription", "/seller", "987654",
            "sessions.json", "demo-key", "/basket", "/courier", "X-Session",
        ):
            assert secret not in text
