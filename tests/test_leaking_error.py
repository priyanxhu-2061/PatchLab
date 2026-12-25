import ast

import pytest

from plab.disguise import disguise
from plab.errors import LabError
from plab.lab import SAMPLE_APPS
from plab.recipes.base import Reply
from plab.recipes.leaking_error import LeakingError
from plab.workspace import copy_project

RECIPE = LeakingError()
HEADER = "from fastapi import APIRouter, HTTPException\nr = APIRouter()\n"
ROUTE = """\
@r.get('/old/{year}')
def a(year: int):
    try:
        return load(year)
    except OSError as error:
        log.warning("Failed: %s", error)
        raise HTTPException(status_code=503, detail="Not now")
"""


def find(tmp_path, code):
    (tmp_path / "main.py").write_bytes((HEADER + code).encode())
    return RECIPE.find(tmp_path)


def plant(tmp_path, code):
    [candidate] = find(tmp_path, code)
    result = RECIPE.plant((HEADER + code).encode(), candidate).decode()
    assert result.startswith(HEADER)
    return result[len(HEADER):]


@pytest.mark.parametrize("name,functions", [
    ("shop", {"get_receipt", "list_returns", "get_delivery"}),
    ("clinic", {"get_lab_report", "list_visits", "get_insurance"}),
    ("school", {"get_certificate", "list_exams", "get_bus"}),
])
def test_finds_sample_app_routes(name, functions):
    found = RECIPE.find(SAMPLE_APPS[name])
    assert {c.function for c in found} == functions
    for candidate in found:
        without_login, works, fails = RECIPE.visits(candidate, name)
        assert not without_login.headers and works.headers == fails.headers != {}
        assert without_login.url == fails.url != works.url
        assert fails.hidden and not without_login.hidden and not works.hidden
        assert RECIPE.visits(candidate, "") == ()


@pytest.mark.parametrize("before,after", [
    ('status_code=503, detail="Not now"', "status_code=503, detail=str(error)"),
    ('detail="Not now", status_code=503', "detail=str(error), status_code=503"),
    ('503, "Not now"', "503, str(error)"),
    ('503, "अहिले छैन"', "503, str(error)"),
    ('503, "Not " "now"', "503, str(error)"),
])
@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_plants(tmp_path, before, after, newline):
    code = (ROUTE + "    # पछि\n").replace("\n", newline)
    old = 'status_code=503, detail="Not now"'
    assert plant(tmp_path, code.replace(old, before)) == code.replace(old, after)


def test_uses_the_name_in_the_handler(tmp_path):
    code = ROUTE.replace("error", "problem")
    assert plant(tmp_path, code) == code.replace('"Not now"', "str(problem)")


@pytest.mark.parametrize("name", SAMPLE_APPS)
def test_plants_after_disguise(tmp_path, name):
    root = tmp_path / "copy"
    copy_project(SAMPLE_APPS[name], root)
    candidates = RECIPE.find(root)
    disguise(root, seed=3)
    for candidate in candidates:
        planted = RECIPE.plant((root / candidate.file).read_bytes(), candidate)
        [handler] = [
            node for function in ast.walk(ast.parse(planted))
            if isinstance(function, ast.FunctionDef) and function.name == candidate.function
            for node in ast.walk(function) if isinstance(node, ast.ExceptHandler)
        ]
        assert f"str({handler.name})" in ast.unparse(handler)


HANDLER = ROUTE[ROUTE.index("    except"):]


@pytest.mark.parametrize("code", [
    ROUTE.replace(" as error", "").replace(", error)", ")"),
    ROUTE.replace(", error)", ")"),
    ROUTE + HANDLER.replace("OSError", "ValueError"),
    ROUTE.replace("        log", "        if year:\n            raise HTTPException(503, 'x')\n        log"),
    ROUTE.replace('"Not now"', "MESSAGE"),
    ROUTE.replace('"Not now"', 'f"Not in {year}"'),
    ROUTE.replace(', detail="Not now"', ""),
    ROUTE.replace("HTTPException(status_code=503, detail=", "OtherError(detail="),
    ROUTE.replace("r.get", "r.post"),
    ROUTE.replace("@r.get('/old/{year}')\n", ""),
])
def test_skips_other_handlers(tmp_path, code):
    assert find(tmp_path, code) == []


def test_impossible_plant_is_refused(tmp_path):
    [candidate] = find(tmp_path, ROUTE)
    with pytest.raises(LabError) as e:
        RECIPE.plant(b"x = 1\n", candidate)
    assert e.value.code == "planting_failed"


@pytest.mark.parametrize("statuses,leaked,safe,is_open,works", [
    ((401, 200, 503), False, True, False, True),   # clean, or another safe message
    ((401, 200, 503), True, False, True, True),    # planted, or still shows an error class
    ((401, 200, 500), False, True, False, False),  # handler removed
    ((401, 503, 503), False, True, False, False),  # fails for everyone
    ((200, 200, 503), False, False, True, True),   # login removed
    ((0, 0, 0), False, False, False, False),
])
def test_rules(statuses, leaked, safe, is_open, works):
    without_login, ordinary, failed = statuses
    replies = Reply(without_login), Reply(ordinary), Reply(failed, leaked)
    assert RECIPE.is_safe(replies) is safe
    assert RECIPE.is_open(replies) is is_open
    assert RECIPE.still_works(replies) is works
