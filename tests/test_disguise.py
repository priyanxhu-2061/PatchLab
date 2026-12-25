from pathlib import Path

import pytest
from conftest import PYTHON
from test_create_lab import command

from plab import lab, store
from plab.disguise import disguise
from plab.lab import SAMPLE_APPS, create_lab
from plab.runner import run_project_tests
from plab.workspace import copy_project, fingerprint, project_files


def disguise_code(tmp_path, code):
    file = tmp_path / "code/main.py"
    file.parent.mkdir(exist_ok=True)
    file.write_bytes(code.encode())
    disguise(file.parent, seed=1)
    return file.read_bytes().decode()


@pytest.mark.parametrize("name", SAMPLE_APPS)
def test_changes_several_files(name, tmp_path, scratch):
    root = tmp_path / "copy"
    copy_project(SAMPLE_APPS[name], root)
    before = {f: f.read_bytes() for f in project_files(root)}
    changed = disguise(root, seed=1)
    assert len(changed) >= 3
    really = {f.relative_to(root).as_posix() for f, code in before.items() if f.read_bytes() != code}
    assert really == set(changed) and not any(f.startswith("tests/") for f in changed)
    result = run_project_tests(PYTHON, root, scratch)
    assert result.state == "passed", result.output


def test_limit(tmp_path):
    copy_project(SAMPLE_APPS["shop"], tmp_path / "copy")
    assert len(disguise(tmp_path / "copy", seed=1, limit=2)) == 2


def test_same_seed_same_result(tmp_path):
    prints = []
    for name in ["a", "b"]:
        copy_project(SAMPLE_APPS["shop"], tmp_path / name)
        disguise(tmp_path / name, seed=7)
        prints.append(fingerprint(tmp_path / name))
    assert prints[0] == prints[1]


def test_renames_every_use(tmp_path):
    code = "def a(q):\r\n    # पहिलो\r\n    गन = 'é'; total = q\r\n    total += 1\r\n    del गन\r\n    return total\r\n"
    result = disguise_code(tmp_path, code)
    assert result != code
    values = {}
    exec(result, values)
    assert values["a"](1) == 2
    assert result.replace("_value", "") == code


@pytest.mark.parametrize("body", [
    "x = 1\n    def b():\n        return x\n    return b()",
    "x = 1\n    class B:\n        y = x\n    return B.y",
    "x = 1\n    return (lambda: x)()",
    "x = 1\n    return [x for _ in 'a'][0]",
    "x = 1\n    return sum(x for _ in 'a')",
    "global x\n    x = 1\n    return x",
    "x = 1\n    return locals()['x']",
    "x = 1\n    return eval('x')",
    "x = 1\n    exec('x')\n    return x",
    "x = 1\n    return vars()['x']",
    "x = 1\n    return f'{x}' and f'{x=}'",
    "import os as x\n    x = x.sep\n    return x",
    "try:\n        x = 1\n    except ValueError as x:\n        pass\n    return x",
    "match q:\n        case [x]:\n            pass\n        case x:\n            x = 1\n    return x",
    "x = 1\n    x_value = 2\n    x_value_value = 3\n    return x_value_value and x_value and x",
])
def test_skips_risky_functions(tmp_path, body):
    code = f"def a(q=0):\n    {body}\n"
    result = disguise_code(tmp_path, code)
    if "x_value" in body:
        assert "    x = 1\n" in result  # its new name is taken
    else:
        assert result == code


def test_parameters_and_strings_are_not_renamed(tmp_path):
    code = (
        "def a(q, *, limit=1):\n    q = q + 1\n    total = {'total': q}\n"
        "    self = dict(total=total)\n    return self\n"
    )
    result = disguise_code(tmp_path, code)
    assert result != code
    values = {}
    exec(result, values)
    assert values["a"](q=1, limit=2) == {"total": {"total": 2}}


def test_lab_is_disguised(sample, home):
    state = create_lab(sample, PYTHON, None)
    planted = store.load_answer(state.lab_id).candidate.file
    lab_root = Path(state.folder)
    changed = {
        f.relative_to(sample).as_posix() for f in project_files(sample)
        if f.read_bytes() != (lab_root / f.relative_to(sample)).read_bytes()
    }
    assert state.disguised is True
    assert planted in changed and len(changed) >= 3


def test_harmful_disguise_is_undone(sample, monkeypatch):
    def break_app(root, seed):
        (root / "app/main.py").write_text("broken(")
        return ["app/main.py"]

    monkeypatch.setattr(lab, "disguise", break_app)
    state = create_lab(sample, PYTHON, None)
    assert state.disguised is False
    assert (Path(state.folder) / "app/main.py").read_bytes() == (sample / "app/main.py").read_bytes()


def test_start_says_when_not_disguised(tmp_path):
    """Nothing in this project can be renamed."""
    project = tmp_path / "plain"
    project.mkdir()
    (project / "main.py").write_text(
        "from fastapi import Depends, FastAPI, HTTPException\napp = FastAPI()\n"
        "def user():\n    raise HTTPException(401)\n"
        "@app.get('/a', dependencies=[Depends(user)])\ndef a():\n    return 1\n"
    )
    _, output = command("start", "--project", project, "--python", PYTHON)
    assert output["ok"] is True and output["disguised"] is False
