import ast
from pathlib import Path

import pytest

from plab.errors import LabError
from plab.recipes import RECIPES
from plab.recipes.base import Candidate, Reply

SAMPLE_APP = Path(__file__).parent.parent / "sample_apps/shop"
RECIPE = RECIPES["missing-login-check"]

HEADER = """\
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Security, status
from fastapi.security import OAuth2PasswordBearer
r = APIRouter()
def user():
    raise HTTPException(status_code=401)
def rate_limit():
    raise HTTPException(status_code=429)
def get_db():
    return 1
"""


def find(tmp_path, code, header=HEADER):
    (tmp_path / "main.py").write_bytes((header + code).encode())
    return RECIPE.find(tmp_path)


def plant(tmp_path, code):
    """Plant the only candidate and return the code that follows the header."""
    [candidate] = find(tmp_path, code)
    result = RECIPE.plant((tmp_path / candidate.file).read_bytes(), candidate).decode()
    assert result.startswith(HEADER)
    return result[len(HEADER):]


def test_finds_sample_app_routes():
    found = {(c.file, c.function, c.method, c.form) for c in RECIPE.find(SAMPLE_APP)}
    assert found == {
        ("app/routers/reports.py", "report_summary", "get", "decorator"),
        ("app/routers/reports.py", "export_report", "get", "decorator"),
        ("app/routers/reports.py", "top_items", "get", "decorator"),
        ("app/routers/admin.py", "read_audit_log", "get", "decorator"),
    }


def test_plants_decorator_form(tmp_path):
    code = '@r.get("/a", dependencies=[Depends(user)])\ndef a():\n    return 1\n'
    assert plant(tmp_path, code) == '@r.get("/a")\ndef a():\n    return 1\n'


def test_plants_when_dependencies_come_first(tmp_path):
    code = '@r.get(dependencies=[Depends(user)], path="/a")\nasync def a():\n    return 1\n'
    assert plant(tmp_path, code) == '@r.get(path="/a")\nasync def a():\n    return 1\n'


@pytest.mark.parametrize("before", [
    "[Depends(rate_limit), Depends(user)]",
    "[Depends(user), Depends(rate_limit)]",
])
def test_keeps_other_dependencies(tmp_path, before):
    code = '@r.get("/a", dependencies=%s)\ndef a():\n    return 1\n'
    assert plant(tmp_path, code % before) == code % "[Depends(rate_limit)]"


def test_plants_parameter_form(tmp_path):
    code = '@r.get("/a")\ndef a(q: int, user: str = Depends(user)):\n    return q\n'
    assert plant(tmp_path, code) == '@r.get("/a")\ndef a(q: int):\n    return q\n'


def test_plants_only_parameter_with_trailing_comma(tmp_path):
    code = '@r.get("/a")\ndef a(\n    u: str = Depends(user),\n):\n    return 1\n'
    assert plant(tmp_path, code) == '@r.get("/a")\ndef a(\n    \n):\n    return 1\n'


def test_plants_annotated_parameter(tmp_path):
    code = '@r.get("/a")\ndef a(u: Annotated[str, Depends(user)], q: int):\n    return q\n'
    assert plant(tmp_path, code) == '@r.get("/a")\ndef a(q: int):\n    return q\n'


def test_skips_used_parameter(tmp_path):
    assert find(tmp_path, '@r.get("/a")\ndef a(u: str = Depends(user)):\n    return u\n') == []


def test_ignores_non_login_dependency(tmp_path):
    assert find(tmp_path, '@r.get("/a")\ndef a(db: int = Depends(get_db)):\n    return 1\n') == []


def test_only_get_routes(tmp_path):
    code = '@r.post("/a", dependencies=[Depends(user)])\ndef a():\n    return 1\n'
    assert find(tmp_path, code) == []


def test_skips_route_with_two_login_checks(tmp_path):
    code = '@r.get("/a", dependencies=[Depends(user)])\ndef a(u: str = Depends(user)):\n    return u\n'
    assert find(tmp_path, code) == []


@pytest.mark.parametrize("check", [
    "def check():\n    raise HTTPException(403)\n",
    "def check():\n    raise HTTPException(status.HTTP_401_UNAUTHORIZED)\n",
    "def check():\n    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)\n",
    "def check():\n    error = HTTPException(status_code=401)\n    raise error\n",
    "scheme = OAuth2PasswordBearer(tokenUrl='t')\ndef check(t: str = Security(scheme)):\n    return t\n",
    "scheme = OAuth2PasswordBearer(tokenUrl='t')\ndef check(t: Annotated[str, Depends(scheme)]):\n    return t\n",
    "async def check(u: str = Depends(user)):\n    return u\n",
])
def test_recognizes_login_functions(tmp_path, check):
    route = '@r.get("/a", dependencies=[Depends(check)])\ndef a():\n    return 1\n'
    assert [c.function for c in find(tmp_path, check + route)] == ["a"]


def test_changes_only_target_bytes(tmp_path):
    before = "# नेपाली टिप्पणी\n".join(HEADER.splitlines(keepends=True))
    route = '@r.get("/क", dependencies=[Depends(user)])  # सुरक्षित\ndef a():\n    return "ठीक"\n'
    source = (before + route).replace("\n", "\r\n").encode()
    (tmp_path / "main.py").write_bytes(source)
    [candidate] = RECIPE.find(tmp_path)
    removed = b", dependencies=[Depends(user)]"
    assert source.count(removed) == 1
    assert RECIPE.plant(source, candidate) == source.replace(removed, b"")


def test_result_is_valid_python():
    for candidate in RECIPE.find(SAMPLE_APP):
        source = (SAMPLE_APP / candidate.file).read_bytes()
        planted = RECIPE.plant(source, candidate)
        assert planted != source
        ast.parse(planted)


def test_skips_tests_and_broken_files(tmp_path):
    route = HEADER + '@r.get("/a", dependencies=[Depends(user)])\ndef a():\n    return 1\n'
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/helper.py").write_text(route)
    (tmp_path / "test_main.py").write_text(route)
    (tmp_path / "broken.py").write_text(route + "def (:\n")
    assert RECIPE.find(tmp_path) == []


def test_unparsable_result_is_refused(tmp_path):
    source = (HEADER + '@r.get("/a")\ndef a(*, u: str = Depends(user)):\n    return 1\n').encode()
    (tmp_path / "main.py").write_bytes(source)
    [candidate] = RECIPE.find(tmp_path)
    with pytest.raises(LabError) as e:
        RECIPE.plant(source, candidate)
    assert e.value.code == "planting_failed"


def test_stale_candidate_is_refused():
    with pytest.raises(LabError) as e:
        RECIPE.plant(b"x = 1\n", Candidate("main.py", "a", "get", 1, "decorator", "user"))
    assert e.value.code == "planting_failed"


@pytest.mark.parametrize("statuses,safe,is_open", [
    ((401, 403), True, False),
    ((401, 200), False, True),
    ((0, 0), False, False),
    ((500, 500), False, False),
])
def test_login_rules(statuses, safe, is_open):
    replies = tuple(map(Reply, statuses))
    assert (RECIPE.is_safe(replies), RECIPE.is_open(replies)) == (safe, is_open)
    assert RECIPE.still_works(replies)
