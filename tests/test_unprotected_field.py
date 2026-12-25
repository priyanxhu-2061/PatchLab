import ast

import pytest

from plab.disguise import disguise
from plab.errors import LabError
from plab.lab import SAMPLE_APPS
from plab.recipes.base import Reply
from plab.recipes.unprotected_field import UnprotectedField
from plab.workspace import copy_project

RECIPE = UnprotectedField()
HEADER = "from fastapi import APIRouter\nr = APIRouter()\n"
ROUTE = "@r.patch('/me')\ndef a(changes: Page):\n    page.update(CALL)\n"
CLEAN = 'changes.model_dump(include={"city"}, exclude_unset=True)'


def find(tmp_path, code):
    (tmp_path / "main.py").write_bytes((HEADER + code).encode())
    return RECIPE.find(tmp_path)


def plant(tmp_path, code):
    [candidate] = find(tmp_path, code)
    result = RECIPE.plant((HEADER + code).encode(), candidate).decode()
    assert result.startswith(HEADER)
    return result[len(HEADER):]


@pytest.mark.parametrize("name,functions", [
    ("shop", {"update_profile", "update_subscription", "update_seller_page"}),
    ("clinic", {"update_staff_profile", "update_shift_request", "update_room_booking"}),
    ("school", {"update_account", "update_homework", "update_club_request"}),
])
def test_finds_sample_app_routes(name, functions):
    found = RECIPE.find(SAMPLE_APPS[name])
    assert {c.function for c in found} == functions and {c.method for c in found} == {"patch"}
    for candidate in found:
        visits = RECIPE.visits(candidate, name)
        assert [v.method for v in visits] == ["patch", "patch", "get", "patch", "get"]
        assert [bool(v.headers) for v in visits] == [False, True, True, True, True]
        assert [bool(v.words) for v in visits] == [False, False, True, False, True]
        assert visits[0].body == visits[1].body != visits[3].body
        assert RECIPE.visits(candidate, "") == ()


@pytest.mark.parametrize("before,after", [
    (CLEAN, "changes.model_dump(exclude_unset=True)"),
    ('changes.model_dump(exclude_unset=True, include={"city", "phone"})',
     "changes.model_dump(exclude_unset=True)"),
    ('changes.model_dump(include=["city"])', "changes.model_dump()"),
    ('changes.model_dump(include=("city",))', "changes.model_dump()"),
    ('changes.model_dump(\n        include={"city"},\n        exclude_unset=True,\n    )',
     "changes.model_dump(\n        exclude_unset=True,\n    )"),
    ('changes.model_dump(mode="json", include={"सहर"}, exclude_unset=True)',
     'changes.model_dump(mode="json", exclude_unset=True)'),
])
@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_plants(tmp_path, before, after, newline):
    code = (ROUTE + "    # पछि\n").replace("\n", newline)
    before, after = before.replace("\n", newline), after.replace("\n", newline)
    assert plant(tmp_path, code.replace("CALL", before)) == code.replace("CALL", after)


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
        assert planted.count(b"include=") == source.count(b"include=") - 1


@pytest.mark.parametrize("code", [
    ROUTE.replace("CALL", "changes.model_dump(exclude_unset=True)"),
    ROUTE.replace("CALL", "changes.model_dump(include=ALLOWED)"),
    ROUTE.replace("CALL", "changes.model_dump(include={'city', EXTRA})"),
    ROUTE.replace("CALL", "changes.model_dump(include={'city': True})"),
    ROUTE.replace("CALL", CLEAN) + f"    return {CLEAN}\n",
    ROUTE.replace("CALL", CLEAN).replace("r.patch", "r.get"),
    ROUTE.replace("CALL", CLEAN).replace("r.patch", "r.post"),
    ROUTE.replace("CALL", CLEAN).replace("@r.patch('/me')\n", ""),
])
def test_skips_other_routes(tmp_path, code):
    assert find(tmp_path, code) == []


def test_impossible_plant_is_refused(tmp_path):
    [candidate] = find(tmp_path, ROUTE.replace("CALL", CLEAN))
    with pytest.raises(LabError) as e:
        RECIPE.plant(b"x = 1\n", candidate)
    assert e.value.code == "planting_failed"


@pytest.mark.parametrize("statuses,saved,stolen,safe,is_open,works", [
    ((401, 200, 200, 200, 200), True, False, True, False, True),    # only allowed fields saved
    ((401, 200, 200, 422, 200), True, False, True, False, True),    # extra fields refused
    ((401, 200, 200, 200, 200), True, True, False, True, True),     # planted, or one field open
    ((401, 200, 200, 200, 200), False, False, True, False, False),  # saves nothing
    ((401, 422, 200, 422, 200), False, False, True, False, False),  # refuses every change
    ((200, 200, 200, 200, 200), True, False, False, True, True),    # login removed
    ((401, 200, 200, 200, 500), True, False, False, False, False),  # page breaks
    ((0, 0, 0, 0, 0), False, False, False, False, False),
])
def test_rules(statuses, saved, stolen, safe, is_open, works):
    found = False, False, saved, False, stolen
    replies = tuple(map(Reply, statuses, found))
    assert RECIPE.is_safe(replies) is safe
    assert RECIPE.is_open(replies) is is_open
    assert RECIPE.still_works(replies) is works
