import base64
import hashlib
import hmac
import json
import subprocess
import time

import pytest
from conftest import PYTHON
from test_create_lab import command

from plab.lab import SAMPLE_APPS
from plab.recipes import RECIPES
from plab.runner import run_project_tests, safe_env

APPS = ["shop", "clinic", "school"]


def test_app_names():
    assert list(SAMPLE_APPS) == APPS


@pytest.mark.parametrize("name", APPS)
def test_app_tests_pass(name, scratch):
    result = run_project_tests(PYTHON, SAMPLE_APPS[name], scratch)
    assert result.state == "passed", result.output


@pytest.mark.parametrize("name", APPS)
def test_every_route_makes_a_valid_lab(name):
    _, output = command("trial", SAMPLE_APPS[name], "--python", PYTHON)
    [result] = output["projects"]
    assert result["error"] is None and result["rejected"] == {}
    assert result["candidates"] == result["valid"] == 16


@pytest.mark.parametrize("name,form", [("shop", "decorator"), ("clinic", "parameter"), ("school", "parameter")])
def test_login_style(name, form):
    candidates = RECIPES["missing-login-check"].find(SAMPLE_APPS[name])
    assert {c.form for c in candidates} == {form}


def test_named_app_is_used():
    code, output = command("start", "--sample", "clinic", "--python", PYTHON)
    assert code == 0 and output["app"] == "clinic"


def test_next_sample_is_different():
    apps = [command("start", "--sample", "--python", PYTHON)[1]["app"] for _ in range(3)]
    assert apps[0] != apps[1] != apps[2]
    assert set(apps) <= set(APPS)


def test_unknown_sample():
    code, output = command("start", "--sample", "bank")
    assert code == 1 and output["code"] == "bad_arguments"


@pytest.mark.parametrize("name", APPS)
def test_visitors_match_the_app(name, scratch):
    visitors = json.loads((SAMPLE_APPS[name].parent / "visitors.json").read_text())[name]
    assert len(visitors) == 3
    code = (
        "import json, sys\nfrom fastapi.testclient import TestClient\nfrom app.main import app\n"
        "c = TestClient(app)\n"
        "print(json.dumps([[c.get(v['own'], headers=v['headers']).status_code,"
        " c.get(v['other'], headers=v['headers']).status_code, c.get(v['other']).status_code]"
        " for v in json.loads(sys.argv[1]).values()]))\n"
    )
    process = subprocess.run(
        [str(PYTHON), "-W", "ignore", "-c", code, json.dumps(visitors)],
        cwd=SAMPLE_APPS[name], env=safe_env(SAMPLE_APPS[name], scratch),
        capture_output=True, text=True, check=True,
    )
    assert json.loads(process.stdout) == [[200, 404, 401]] * 3


@pytest.mark.parametrize("name", APPS)
def test_owner_routes_are_not_login_candidates(name):
    assert len(RECIPES["missing-login-check"].find(SAMPLE_APPS[name])) == 4


@pytest.mark.parametrize("name", APPS)
def test_lookups_match_the_app(name, scratch):
    lookups = json.loads((SAMPLE_APPS[name].parent / "lookups.json").read_text())[name]
    assert len(lookups) == 3
    code = (
        "import json, sys\nfrom fastapi.testclient import TestClient\nfrom app.main import app\n"
        "c = TestClient(app)\n"
        "def ask(v, key, headers):\n"
        "    return c.get(v['path'], params={'name': v[key]}, headers=headers).status_code\n"
        "print(json.dumps([[ask(v, 'plain', v['headers']), ask(v, 'apostrophe', v['headers']),"
        " ask(v, 'plain', {})] for v in json.loads(sys.argv[1]).values()]))\n"
    )
    process = subprocess.run(
        [str(PYTHON), "-W", "ignore", "-c", code, json.dumps(lookups)],
        cwd=SAMPLE_APPS[name], env=safe_env(SAMPLE_APPS[name], scratch),
        capture_output=True, text=True, check=True,
    )
    assert json.loads(process.stdout) == [[200, 200, 401]] * 3
    assert all("'" in lookup["apostrophe"] for lookup in lookups.values())


@pytest.mark.parametrize("name", APPS)
def test_lookup_routes_fit_no_older_recipe(name):
    assert (SAMPLE_APPS[name] / "app/database.py").is_file()
    assert len(RECIPES["missing-login-check"].find(SAMPLE_APPS[name])) == 4
    assert len(RECIPES["missing-owner-check"].find(SAMPLE_APPS[name])) == 3


@pytest.mark.parametrize("name", APPS)
def test_failures_match_the_app(name, scratch):
    failures = json.loads((SAMPLE_APPS[name].parent / "failures.json").read_text())[name]
    assert len(failures) == 3
    code = (
        "import json, sys\nfrom fastapi.testclient import TestClient\nfrom app.main import app\n"
        "c = TestClient(app)\nresults = []\n"
        "for f in json.loads(sys.argv[1]).values():\n"
        "    failed = c.get(f['fails'], headers=f['headers'])\n"
        "    leaked = any(word.lower() in failed.text.lower() for word in f['hidden'])\n"
        "    results.append([c.get(f['works'], headers=f['headers']).status_code,"
        " failed.status_code, leaked, c.get(f['fails']).status_code])\n"
        "print(json.dumps(results))\n"
    )
    process = subprocess.run(
        [str(PYTHON), "-W", "ignore", "-c", code, json.dumps(failures)],
        cwd=SAMPLE_APPS[name], env=safe_env(SAMPLE_APPS[name], scratch),
        capture_output=True, text=True, check=True,
    )
    assert json.loads(process.stdout) == [[200, 503, False, 401]] * 3


@pytest.mark.parametrize("name", APPS)
def test_failing_routes_fit_no_older_recipe(name):
    assert (SAMPLE_APPS[name] / "app/partner.py").is_file()
    older = ("missing-login-check", "missing-owner-check", "raw-sql-query")
    assert [len(RECIPES[recipe].find(SAMPLE_APPS[name])) for recipe in older] == [4, 3, 3]


def changes_of(name):
    return json.loads((SAMPLE_APPS[name].parent / "changes.json").read_text())[name]


@pytest.mark.parametrize("name", APPS)
def test_changes_match_the_app(name, scratch):
    changes = changes_of(name)
    assert len(changes) == 3
    code = (
        "import json, sys\nfrom fastapi.testclient import TestClient\nfrom app.main import app\n"
        "c = TestClient(app)\nresults = []\n"
        "for x in json.loads(sys.argv[1]).values():\n"
        "    def shows(words):\n"
        "        text = c.get(x['path'], headers=x['headers']).text.lower()\n"
        "        return [word.lower() in text for word in words]\n"
        "    def send(body, headers):\n"
        "        return c.patch(x['path'], json=body, headers=headers).status_code\n"
        "    results.append([any(shows(x['saved'] + x['stolen'])), send(x['change'], {}),"
        " send(x['change'], x['headers']), all(shows(x['saved'])),"
        " send(x['attack'], x['headers']), any(shows(x['stolen']))])\n"
        "print(json.dumps(results))\n"
    )
    process = subprocess.run(
        [str(PYTHON), "-W", "ignore", "-c", code, json.dumps(changes)],
        cwd=SAMPLE_APPS[name], env=safe_env(SAMPLE_APPS[name], scratch),
        capture_output=True, text=True, check=True,
    )
    assert json.loads(process.stdout) == [[False, 401, 200, True, 200, False]] * 3


@pytest.mark.parametrize("name", APPS)
def test_attack_covers_every_protected_field(name):
    for change in changes_of(name).values():
        assert len(change["attack"].keys() - change["change"].keys()) == len(change["stolen"]) == 2


@pytest.mark.parametrize("name", APPS)
def test_change_routes_fit_no_older_recipe(name):
    assert (SAMPLE_APPS[name] / "app/routers/pages.py").is_file()
    older = ("missing-login-check", "missing-owner-check", "raw-sql-query", "leaking-error")
    assert [len(RECIPES[recipe].find(SAMPLE_APPS[name])) for recipe in older] == [4, 3, 3, 3]


def signed(key, seconds, **data):
    data["expires"] = time.time() + seconds
    text = base64.urlsafe_b64encode(json.dumps(data).encode()).decode()
    return f"{text}.{hmac.new(key.encode(), text.encode(), hashlib.sha256).hexdigest()}"


@pytest.mark.parametrize("name", APPS)
def test_sessions_match_the_app(name, scratch):
    app = json.loads((SAMPLE_APPS[name].parent / "sessions.json").read_text())[name]
    assert len(app["logins"]) == 3
    requests = []
    for login in app["logins"].values():
        who = {"name": login["name"], "kind": login["kind"]}
        tokens = [
            signed(app["key"], 600, **who), signed(app["key"], -600, **who),
            signed("wrong", 600, **who), signed(app["key"], 600, name=login["name"], kind="other"),
            "", "x", "é.é",
        ]
        requests.append([login["path"], login["header"], tokens])
    code = (
        "import json, sys\nfrom fastapi.testclient import TestClient\nfrom app.main import app\n"
        "c = TestClient(app)\n"
        "print(json.dumps([[c.get(p, headers={h: t.encode()}).status_code for t in tokens]"
        " + [c.get(p).status_code] for p, h, tokens in json.loads(sys.argv[1])]))\n"
    )
    process = subprocess.run(
        [str(PYTHON), "-W", "ignore", "-c", code, json.dumps(requests)],
        cwd=SAMPLE_APPS[name], env=safe_env(SAMPLE_APPS[name], scratch),
        capture_output=True, text=True, check=True,
    )
    assert json.loads(process.stdout) == [[200] + [401] * 7] * 3


@pytest.mark.parametrize("name", APPS)
def test_session_routes_fit_no_older_recipe(name):
    assert (SAMPLE_APPS[name] / "app/sessions.py").is_file()
    older = (
        "missing-login-check", "missing-owner-check", "raw-sql-query", "leaking-error",
        "unprotected-field",
    )
    assert [len(RECIPES[recipe].find(SAMPLE_APPS[name])) for recipe in older] == [4, 3, 3, 3, 3]
