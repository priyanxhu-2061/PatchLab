import ast
import base64
import json
import os
import time

import pytest
from conftest import PYTHON

from plab import runner
from plab.disguise import disguise
from plab.errors import LabError
from plab.lab import SAMPLE_APPS
from plab.recipes.base import Reply
from plab.recipes.expired_login import ExpiredLogin
from plab.workspace import copy_project

RECIPE = ExpiredLogin()
HEADER = "import time\nfrom fastapi import Header, HTTPException\n"
START = "def user(token: str = Header('')):\n    session = read(token)\n"
CHECK = "    if session['ends'] <= time.time():\n        raise HTTPException(status_code=401)\n"
END = "    return session\n"


def find(tmp_path, code):
    (tmp_path / "main.py").write_bytes((HEADER + code).encode())
    return RECIPE.find(tmp_path)


def plant(tmp_path, code):
    [candidate] = find(tmp_path, code)
    result = RECIPE.plant((HEADER + code).encode(), candidate).decode()
    assert result.startswith(HEADER)
    return result[len(HEADER):]


@pytest.mark.parametrize("name,functions", [
    ("shop", {"browser_user", "phone_user", "courier_user"}),
    ("clinic", {"desk_user", "tablet_user", "visiting_user"}),
    ("school", {"web_user", "parent_user", "exam_user"}),
])
def test_finds_sample_app_functions(name, functions):
    found = RECIPE.find(SAMPLE_APPS[name])
    assert {c.function for c in found} == functions
    for candidate in found:
        visits = RECIPE.visits(candidate, name)
        assert [bool(v.headers) for v in visits] == [False, True, True, True]
        assert len({v.url for v in visits}) == 1 and visits[0].url
        assert RECIPE.visits(candidate, "") == ()


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
@pytest.mark.parametrize("test", [
    "session['ends'] <= time.time()",
    "session.ends < time.time()",
    "time.time() >= session['ends']",
])
def test_plants_guard(tmp_path, test, newline):
    check = CHECK.replace("session['ends'] <= time.time()", test).replace("\n", newline)
    before = START.replace("\n", newline)
    after = ("    # पछि\n" + END).replace("\n", newline)
    assert plant(tmp_path, before + check + after) == before + after


def test_plants_condition(tmp_path):
    code = START + CHECK.replace("if ", "if session is None or ") + END
    assert plant(tmp_path, code) == START + CHECK.replace(
        "if session['ends'] <= time.time()", "if session is None"
    ) + END


@pytest.mark.parametrize("name", SAMPLE_APPS)
def test_plants_after_disguise(tmp_path, name):
    root = tmp_path / "copy"
    copy_project(SAMPLE_APPS[name], root)
    candidates = RECIPE.find(root)
    disguise(root, seed=3)
    for candidate in candidates:
        source = (root / candidate.file).read_bytes()
        planted = RECIPE.plant(source, candidate)
        ast.parse(planted)
        assert planted.count(b"time.time()") == source.count(b"time.time()") - 1


@pytest.mark.parametrize("code", [
    "@r.get('/a')\n" + START + CHECK + END,
    START + CHECK + CHECK + END,
    START + CHECK + "    else:\n        pass\n" + END,
    START + CHECK.replace("401", "500") + END,
    START + CHECK.replace("raise", "log()\n        raise") + END,
    START + CHECK.replace("time.time()", "limit") + END,
    START + CHECK.replace("<=", "!=") + END,
    START + CHECK.replace("if ", "if session and ") + END,
])
def test_skips_other_functions(tmp_path, code):
    assert find(tmp_path, code) == []


def test_impossible_plant_is_refused(tmp_path):
    [candidate] = find(tmp_path, START + CHECK + END)
    with pytest.raises(LabError) as e:
        RECIPE.plant(b"x = 1\n", candidate)
    assert e.value.code == "planting_failed"


def test_tokens_are_fresh(monkeypatch):
    candidate = RECIPE.find(SAMPLE_APPS["shop"])[0]

    def end_times(now):
        monkeypatch.setattr(time, "time", lambda: now)
        visits = RECIPE.visits(candidate, "shop")
        tokens = [value for visit in visits for value in visit.headers.values()]
        return [json.loads(base64.urlsafe_b64decode(t.split(".")[0]))["expires"] for t in tokens]

    assert end_times(1_000_000) == [1_000_600, 1_000_600, 999_400]
    assert end_times(9_000_000) == [9_000_600, 9_000_600, 8_999_400]


@pytest.mark.skipif(os.name == "nt", reason="Windows ignores this way to set the time zone")
def test_clock_mistake_is_noticed(tmp_path, monkeypatch):
    root, scratch = tmp_path / "lab", tmp_path / "scratch"
    scratch.mkdir()
    copy_project(SAMPLE_APPS["shop"], root)
    file = root / "app/sessions.py"
    text = file.read_text()
    mistake = text.replace(
        'if session["expires"] <= time.time():',
        'if datetime.fromtimestamp(session["expires"]) <= datetime.utcnow():',
    )
    assert mistake != text
    file.write_text("from datetime import datetime\n" + mistake)
    monkeypatch.setenv("TZ", "Asia/Kathmandu")
    monkeypatch.setattr(runner, "KEPT_VARIABLES", (*runner.KEPT_VARIABLES, "TZ"))
    candidate = RECIPE.find(SAMPLE_APPS["shop"])[0]
    replies = runner.probe(
        PYTHON, root, candidate, scratch, RECIPE.visits(candidate, "shop")
    ).replies
    assert [reply.status for reply in replies] == [401, 401, 200, 200]
    assert not RECIPE.is_safe(replies)


@pytest.mark.parametrize("statuses,safe,is_open,works", [
    ((401, 401, 200, 401), True, False, True),    # the end time is checked
    ((401, 401, 200, 200), False, True, True),    # planted, or a clock mistake
    ((401, 401, 401, 200), False, True, False),   # comparison the wrong way round
    ((401, 401, 401, 401), True, False, False),   # refuses everyone
    ((500, 200, 200, 200), False, True, True),    # signature check removed
    ((0, 0, 0, 0), False, False, False),
])
def test_rules(statuses, safe, is_open, works):
    replies = tuple(map(Reply, statuses))
    assert RECIPE.is_safe(replies) is safe
    assert RECIPE.is_open(replies) is is_open
    assert RECIPE.still_works(replies) is works
