import ast

import pytest
from conftest import PYTHON

from plab import runner
from plab.errors import LabError
from plab.login import functions_in, get_route
from plab.recipes import RECIPES
from plab.recipes.base import Candidate, Reply, Visit
from plab.runner import find_app, find_python, probe, run_project_tests, safe_env

RECIPE = RECIPES["missing-login-check"]
VISITS = RECIPE.visits(None, "")
ANY = Candidate("main.py", "a", "get", 1, "decorator", "user")


def summary_route(root):
    return next(c for c in RECIPE.find(root) if c.function == "report_summary")


def write_app(root, code):
    root.mkdir(exist_ok=True)
    (root / "main.py").write_text("from fastapi import FastAPI\n" + code, encoding="utf-8")
    return root


def statuses(result):
    return tuple(reply.status for reply in result.replies)


def test_sample_route_is_protected(sample, scratch):
    result = probe(PYTHON, sample, summary_route(sample), scratch, VISITS)
    assert statuses(result) == (401, 401)
    assert RECIPE.is_safe(result.replies)
    assert ("get", "/reports/summary") in result.routes


def test_planted_route_is_open(sample, scratch):
    candidate = summary_route(sample)
    file = sample / candidate.file
    file.write_bytes(RECIPE.plant(file.read_bytes(), candidate))
    result = probe(PYTHON, sample, candidate, scratch, VISITS)
    assert statuses(result) == (200, 200)
    assert not RECIPE.is_safe(result.replies)


def test_path_parameters_and_noisy_output(tmp_path, scratch):
    root = write_app(tmp_path / "p", (
        "import atexit\nprint('PATCHLAB_RESULT')\nprint('{}')\n"
        "atexit.register(print, 'bye')\napp = FastAPI()\n"
        "@app.get('/items/{item_id}/x')\ndef a(item_id: int):\n    return item_id\n"
    ))
    assert statuses(probe(PYTHON, root, ANY, scratch, VISITS)) == (200, 200)


def test_visits_with_their_own_url(tmp_path, scratch):
    root = write_app(tmp_path / "p", (
        "from fastapi import Header\napp = FastAPI()\n"
        "@app.get('/items/{item_id}')\ndef a(item_id: int, x_who: str = Header('')):\n"
        "    return {}['missing'] if item_id == 7 and x_who == 'me' else 1\n"
    ))
    visits = (Visit({"X-Who": "me"}, "/items/7"), Visit({}, "/items/7"), Visit({"X-Who": "me"}))
    assert statuses(probe(PYTHON, root, ANY, scratch, visits)) == (500, 200, 200)
    missing = Candidate("main.py", "b", "get", 1, "decorator", "user")
    assert statuses(probe(PYTHON, root, missing, scratch, visits)) == (0, 0, 0)


LEAKY = """
from fastapi import Response
app = FastAPI()
@app.get("/a")
def a(response: Response):
    response.headers["X-Debug"] = "Table-Orders"
    return "No such file: /srv/app"
"""


@pytest.mark.parametrize("words,found", [
    (("/srv/app",), True),
    (("other", "NO SUCH FILE"), True),
    (("table-orders",), True),
    (("other",), False),
    ((), False),
])
def test_words_in_answer(tmp_path, scratch, words, found):
    root = write_app(tmp_path / "p", LEAKY)
    [reply] = probe(PYTHON, root, ANY, scratch, (Visit({}, "/a", words),)).replies
    assert reply == Reply(200, found)


NOTE = """
from fastapi import Body
app = FastAPI()
notes = ["old"]
@app.get("/a")
def a():
    return notes
@app.patch("/a")
def change(text: str = Body(embed=True)):
    notes[0] = text
"""
CHANGE = Candidate("main.py", "change", "patch", 1, "", "")


def test_visits_can_change_data(tmp_path, scratch):
    root = write_app(tmp_path / "p", NOTE)
    read = Visit({}, "/a", ("new",), method="get")
    visits = read, Visit({}, "/a", body={"text": "new"}), read, Visit({}, "/a", body={})
    expected = Reply(200), Reply(200), Reply(200, True), Reply(422)
    assert probe(PYTHON, root, CHANGE, scratch, visits).replies == expected
    # Each probe is a new process, so the change is gone.
    assert probe(PYTHON, root, CHANGE, scratch, visits).replies == expected


def test_get_route():
    code = "@r.patch('/a')\ndef a(): pass\n@r.get('/b')\n@r.get('/c')\ndef b(): pass\n"
    a, b = functions_in(ast.parse(code))
    assert get_route(a, "patch") is not None and get_route(a) is None
    assert get_route(b) is None


def test_answer_text_is_not_returned(tmp_path, scratch, monkeypatch):
    outputs = []
    run = runner._run

    def record(*args):
        process = run(*args)
        outputs.append(process.stdout)
        return process

    monkeypatch.setattr(runner, "_run", record)
    root = write_app(tmp_path / "p", LEAKY)
    probe(PYTHON, root, ANY, scratch, (Visit({}, "/a", ("/srv/app",)),))
    assert len(outputs) == 1 and "No such file" not in outputs[0]


def test_redirect_to_login_page_is_not_followed(tmp_path, scratch):
    root = write_app(tmp_path / "p", (
        "from fastapi.responses import RedirectResponse\napp = FastAPI()\n"
        "@app.get('/a')\ndef a():\n    return RedirectResponse('/login')\n"
        "@app.get('/login')\ndef login():\n    return 1\n"
    ))
    assert statuses(probe(PYTHON, root, ANY, scratch, VISITS)) == (307, 307)


def test_missing_route_gives_zero(tmp_path, scratch):
    root = write_app(tmp_path / "p", "app = FastAPI()\n@app.get('/b')\ndef b():\n    return 1\n")
    result = probe(PYTHON, root, ANY, scratch, VISITS)
    assert statuses(result) == (0, 0) and result.routes == {("get", "/b")}
    assert not RECIPE.is_safe(result.replies)


def test_startup_code_does_not_run(tmp_path, scratch):
    root = write_app(tmp_path / "p", (
        "from contextlib import asynccontextmanager\n"
        "@asynccontextmanager\nasync def life(app):\n    raise RuntimeError('started')\n    yield\n"
        "app = FastAPI(lifespan=life)\n@app.get('/a')\ndef a():\n    return 1\n"
    ))
    assert statuses(probe(PYTHON, root, ANY, scratch, VISITS)) == (200, 200)


def test_environment_hides_user_secrets(tmp_path, scratch, monkeypatch):
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "real")
    env = safe_env(tmp_path, scratch)
    assert "AWS_SECRET_ACCESS_KEY" not in env
    assert env["DATABASE_URL"].startswith("sqlite:///")
    assert scratch.as_posix() in env["DATABASE_URL"]
    assert env["HOME"] == env["USERPROFILE"] == str(scratch)


def test_env_example_values_are_used(tmp_path, scratch):
    (tmp_path / ".env.example").write_text(
        "# comment\nAPP_MODE=demo\nexport NAME='two words' # note\n"
        "DATABASE_URL=postgresql://localhost/app\nPATH=/nowhere\n",
        encoding="utf-8",
    )
    env = safe_env(tmp_path, scratch)
    assert env["APP_MODE"] == "demo" and env["NAME"] == "two words"
    assert env["DATABASE_URL"].startswith("sqlite:///")
    assert env["PATH"] != "/nowhere"


def test_outside_import_is_refused(tmp_path, scratch, monkeypatch):
    original = write_app(tmp_path / "original", "app = FastAPI()\n")
    (original / "main.py").rename(original / "realapp.py")
    lab = tmp_path / "lab"
    lab.mkdir()
    # Same effect as an editable install: the module is only importable from the original.
    use_path(monkeypatch, original)
    monkeypatch.setattr(runner, "find_app", lambda root: ("realapp", "app"))
    with pytest.raises(LabError) as e:
        probe(PYTHON, lab, ANY, scratch, VISITS)
    assert e.value.code == "wrong_project_loaded"


def test_route_file_from_original_is_refused(tmp_path, scratch, monkeypatch):
    """The app itself comes from the copy, but it imports a package from the original."""
    route = (
        "from fastapi import APIRouter\nrouter = APIRouter()\n"
        "@router.get('/a')\ndef a():\n    return 1\n"
    )
    for root in [tmp_path / "original", tmp_path / "lab"]:
        (root / "lib/shop").mkdir(parents=True)
        (root / "lib/shop/routes.py").write_text(route)
        write_app(root, "from shop.routes import router\napp = FastAPI()\napp.include_router(router)\n")
    use_path(monkeypatch, tmp_path / "original/lib")
    candidate = Candidate("lib/shop/routes.py", "a", "get", 4, "decorator", "user")
    with pytest.raises(LabError) as e:
        probe(PYTHON, tmp_path / "lab", candidate, scratch, VISITS)
    assert e.value.code == "wrong_project_loaded"


def use_path(monkeypatch, folder):
    def env(root, scratch):
        result = safe_env(root, scratch)
        result["PYTHONPATH"] += runner.os.pathsep + str(folder)
        return result
    monkeypatch.setattr(runner, "safe_env", env)


def test_missing_python_environment(tmp_path):
    for override in [None, tmp_path / "nothing"]:
        with pytest.raises(LabError) as e:
            find_python(tmp_path, override)
        assert e.value.code == "no_environment"


@pytest.mark.parametrize("name", [".venv/bin/python", "venv/Scripts/python.exe"])
def test_finds_python_environment(tmp_path, name):
    python = tmp_path / name
    python.parent.mkdir(parents=True)
    python.write_text("")
    assert find_python(tmp_path, None) == python


def test_broken_app_reports_reason(tmp_path, scratch):
    root = write_app(tmp_path / "p", "app = FastAPI()\nraise RuntimeError('boom')\n")
    with pytest.raises(LabError) as e:
        probe(PYTHON, root, ANY, scratch, VISITS)
    assert e.value.code == "app_does_not_start" and "boom" in e.value.message


def test_app_that_exits_reports_reason(tmp_path, scratch):
    root = write_app(tmp_path / "p", "app = FastAPI()\nimport os\nos._exit(3)\n")
    with pytest.raises(LabError) as e:
        probe(PYTHON, root, ANY, scratch, VISITS)
    assert e.value.code == "app_does_not_start"


def test_missing_test_client_names_package(tmp_path, scratch):
    # An empty Python environment has neither httpx nor httpx2.
    import subprocess
    import sys
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(tmp_path / "v")], check=True)
    python = next(p for p in [tmp_path / "v/bin/python", tmp_path / "v/Scripts/python.exe"] if p.exists())
    root = write_app(tmp_path / "p", "app = FastAPI()\n")
    with pytest.raises(LabError) as e:
        probe(python, root, ANY, scratch, VISITS)
    assert e.value.code == "missing_test_client" and "httpx" in e.value.message


def test_slow_project_times_out(tmp_path, scratch, monkeypatch):
    monkeypatch.setattr(runner, "TIMEOUT", 1)
    root = write_app(tmp_path / "p", "import time\napp = FastAPI()\ntime.sleep(30)\n")
    with pytest.raises(LabError) as e:
        probe(PYTHON, root, ANY, scratch, VISITS)
    assert e.value.code == "timed_out"


def test_find_app(sample, tmp_path):
    assert find_app(sample) == ("app.main", "app")
    root = tmp_path / "other"
    (root / "src/shop").mkdir(parents=True)
    (root / "src/shop/server.py").write_text("import fastapi\napi: object = fastapi.FastAPI()\n")
    assert find_app(root) == ("shop.server", "api")


def test_project_without_app(tmp_path):
    with pytest.raises(LabError) as e:
        find_app(tmp_path)
    assert e.value.code == "app_not_found"


def test_project_tests_pass_and_fail(sample, scratch):
    assert run_project_tests(PYTHON, sample, scratch).state == "passed"
    (sample / "tests/test_bad.py").write_text("def test_bad():\n    assert 'left' == 'right'\n")
    result = run_project_tests(PYTHON, sample, scratch)
    assert result.state == "failed" and "left" in result.output
    assert len(result.output.splitlines()) <= 40


def test_project_without_tests(tmp_path, scratch):
    root = write_app(tmp_path / "p", "app = FastAPI()\n")
    assert run_project_tests(PYTHON, root, scratch).state == "none"
    (root / "test_empty.py").write_text("x = 1\n")
    assert run_project_tests(PYTHON, root, scratch).state == "none"


def test_probe_without_route_function(tmp_path, scratch):
    root = write_app(tmp_path / "p", "app = FastAPI()\n@app.get('/a')\ndef a(): return 1\n")
    helper = Candidate("main.py", "helper", "get", 1, "", "")
    result = probe(PYTHON, root, helper, scratch, (Visit({}, "/a"), Visit({}, "/missing")))
    assert statuses(result) == (200, 404) and result.path == ""


def test_missing_route_is_still_noticed(tmp_path, scratch):
    root = write_app(tmp_path / "p", "app = FastAPI()\n@app.get('/a')\ndef a(): return 1\n")
    helper = Candidate("main.py", "helper", "get", 1, "", "")
    result = probe(PYTHON, root, helper, scratch, (Visit({}, "/a"), Visit({})))
    assert statuses(result) == (0, 0)
