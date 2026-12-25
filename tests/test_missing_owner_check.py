import ast

import pytest

from plab.disguise import disguise
from plab.errors import LabError
from plab.lab import SAMPLE_APPS
from plab.recipes import RECIPES
from plab.recipes.base import Reply
from plab.workspace import copy_project

RECIPE = RECIPES["missing-owner-check"]
HEADER = """\
from fastapi import APIRouter, Depends, HTTPException, status
r = APIRouter()
def user():
    raise HTTPException(status_code=401)
"""
ROUTE = "@r.get('/orders/{id}')\ndef a(id: int, user: dict = Depends(user)):\n    order = load(id)\n"
GUARD = "    if order['owner'] != user['name']:\n        raise HTTPException(status_code=404)\n"


def find(tmp_path, code):
    (tmp_path / "main.py").write_bytes((HEADER + code).encode())
    return RECIPE.find(tmp_path)


def plant(tmp_path, code):
    [candidate] = find(tmp_path, code)
    result = RECIPE.plant((HEADER + code).encode(), candidate).decode()
    assert result.startswith(HEADER)
    return result[len(HEADER):]


@pytest.mark.parametrize("name,form,functions", [
    ("shop", "guard", {"get_order", "get_invoice", "get_address"}),
    ("clinic", "condition", {"get_appointment", "get_note", "get_referral"}),
    ("school", "guard", {"get_grade", "get_essay", "get_message"}),
])
def test_finds_sample_app_routes(name, form, functions):
    found = RECIPE.find(SAMPLE_APPS[name])
    assert {c.function for c in found} == functions and {c.form for c in found} == {form}
    for candidate in found:
        assert len(RECIPE.visits(candidate, name)) == 3
        assert RECIPE.visits(candidate, "") == ()


def test_plants_guard(tmp_path):
    before = "# पहिलो\r\n" + ROUTE.replace("\n", "\r\n") + "    # बीचमा\r\n"
    after = "    # पछि\r\n    return order\r\n"
    guard = GUARD.replace("\n", "\r\n")
    assert plant(tmp_path, before + guard + after) == before + after


@pytest.mark.parametrize("before,after", [
    ("order is None or order['owner'] != user['name']", "order is None"),
    ("not order or order.hidden or user['name'] != order['owner']", "not order or order.hidden"),
])
def test_plants_condition(tmp_path, before, after):
    code = ROUTE + "    if CHECK:\n        raise HTTPException(404)\n    return order\n"
    assert plant(tmp_path, code.replace("CHECK", before)) == code.replace("CHECK", after)


@pytest.mark.parametrize("code", [
    ROUTE + "    if order.owner_id != user.id:\n        raise HTTPException(status.HTTP_403_FORBIDDEN)\n    return order\n",
    ROUTE + GUARD.replace("404", "status.HTTP_404_NOT_FOUND") + "    return order\n",
    ROUTE.replace("def a", "async def a") + GUARD + "    return order\n",
])
def test_other_styles(tmp_path, code):
    assert [c.function for c in find(tmp_path, code)] == ["a"]


@pytest.mark.parametrize("name", SAMPLE_APPS)
def test_finds_check_after_disguise(tmp_path, name):
    root = tmp_path / "copy"
    copy_project(SAMPLE_APPS[name], root)
    candidates = RECIPE.find(root)
    disguise(root, seed=3)
    for candidate in candidates:
        source = (root / candidate.file).read_bytes()
        planted = RECIPE.plant(source, candidate)
        ast.parse(planted)
        assert source.count(b"!=") == planted.count(b"!=") + 1


@pytest.mark.parametrize("check", [
    "order is None",
    "user['role'] != 'admin'",
    "order['owner'] == user['name']",
    "order['owner'] != 'x'",
    "user['a'] != user['b']",
    "order['owner'] != user['name'] and order['private']",
    "order['owner'] != user['name'] or order is None",
])
def test_skips_unrelated_checks(tmp_path, check):
    code = ROUTE + f"    if {check}:\n        raise HTTPException(404)\n    return order\n"
    assert find(tmp_path, code) == []


@pytest.mark.parametrize("code", [
    ROUTE + GUARD + "    else:\n        pass\n    return order\n",
    ROUTE + GUARD + GUARD + "    return order\n",
    ROUTE + GUARD.replace("raise", "print(1)\n        raise") + "    return order\n",
    ROUTE + GUARD.replace("404", "500") + "    return order\n",
    ROUTE.replace("/{id}", "") + GUARD + "    return order\n",
    ROUTE.replace("r.get", "r.delete") + GUARD + "    return order\n",
    ROUTE.replace("Depends(user)", "None") + GUARD + "    return order\n",
])
def test_skips_other_routes(tmp_path, code):
    assert find(tmp_path, code) == []


def test_impossible_plant_is_refused(tmp_path):
    code = ROUTE.replace("    order = load(id)\n", "") + GUARD.replace("order['owner']", "id")
    [candidate] = find(tmp_path, code)
    with pytest.raises(LabError) as e:
        RECIPE.plant((HEADER + code).encode(), candidate)
    assert e.value.code == "planting_failed"


@pytest.mark.parametrize("statuses,safe,is_open,works", [
    ((401, 200, 404), True, False, True),
    ((403, 200, 403), True, False, True),
    ((401, 200, 200), False, True, True),
    ((401, 404, 404), True, False, False),
    ((200, 200, 404), False, True, True),
    ((401, 200, 500), False, False, True),
    ((0, 0, 0), False, False, False),
])
def test_owner_rules(statuses, safe, is_open, works):
    replies = tuple(map(Reply, statuses))
    assert RECIPE.is_safe(replies) is safe
    assert RECIPE.is_open(replies) is is_open
    assert RECIPE.still_works(replies) is works
