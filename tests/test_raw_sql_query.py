import ast
from urllib.parse import parse_qs, urlsplit

import pytest

from plab.disguise import disguise
from plab.errors import LabError
from plab.lab import SAMPLE_APPS
from plab.recipes.base import Reply
from plab.recipes.raw_sql_query import RawSqlQuery
from plab.workspace import copy_project

RECIPE = RawSqlQuery()
HEADER = "from fastapi import APIRouter\nfrom app.database import db\nr = APIRouter()\n"
ROUTE = "@r.get('/find')\ndef a(name: str, limit: int, user: dict = None):\n"
ONE = 'db.execute("SELECT * FROM t WHERE name = ?", (name,))'


def find(tmp_path, code):
    (tmp_path / "main.py").write_bytes((HEADER + code).encode())
    return RECIPE.find(tmp_path)


def plant(tmp_path, code):
    [candidate] = find(tmp_path, code)
    result = RECIPE.plant((HEADER + code).encode(), candidate).decode()
    assert result.startswith(HEADER)
    return result[len(HEADER):]


@pytest.mark.parametrize("name,functions", [
    ("shop", {"find_wish", "find_gift_card", "find_review"}),
    ("clinic", {"find_supply", "find_device", "find_contact"}),
    ("school", {"find_club", "find_book", "find_trip"}),
])
def test_finds_sample_app_routes(name, functions):
    found = RECIPE.find(SAMPLE_APPS[name])
    assert {c.function for c in found} == functions
    for candidate in found:
        assert len(RECIPE.visits(candidate, name)) == 5
        assert RECIPE.visits(candidate, "") == ()


@pytest.mark.parametrize("before,after", [
    (ONE, "db.execute(f\"SELECT * FROM t WHERE name = '{name}'\")"),
    (
        'db.execute("SELECT * FROM t WHERE owner = ? AND name = ?", (user["name"], name))',
        "db.execute(f\"SELECT * FROM t WHERE owner = ? AND name = '{name}'\", (user[\"name\"],))",
    ),
    (
        'db.execute("SELECT * FROM t WHERE a = ? AND name = ? AND b = ?", (user.a, name, limit))',
        "db.execute(f\"SELECT * FROM t WHERE a = ? AND name = '{name}' AND b = ?\", (user.a, limit))",
    ),
    (
        'db.execute(\n        """\n        SELECT * FROM t\n        WHERE name = ?\n        """,\n'
        "        (name,),\n    )",
        'db.execute(\n        f"""\n        SELECT * FROM t\n        WHERE name = \'{name}\'\n'
        '        """,\n    )',
    ),
])
@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_plants(tmp_path, before, after, newline):
    code = ROUTE + "    # पहिलो\n    x = 'é'; row = CALL  # पछि\n    return row\n"
    code = code.replace("\n", newline)
    before, after = before.replace("\n", newline), after.replace("\n", newline)
    assert plant(tmp_path, code.replace("CALL", before)) == code.replace("CALL", after)


def test_text_parameter_first(tmp_path):
    query = 'db.execute("SELECT * FROM t WHERE name = ? AND owner = ?", (name, user["id"]))'
    assert plant(tmp_path, ROUTE + f"    return {query}\n") == ROUTE + (
        "    return db.execute(f\"SELECT * FROM t WHERE name = '{name}' AND owner = ?\", "
        "(user[\"id\"],))\n"
    )


@pytest.mark.parametrize("name", SAMPLE_APPS)
def test_plants_after_disguise(tmp_path, name):
    root = tmp_path / "copy"
    copy_project(SAMPLE_APPS[name], root)
    candidates = RECIPE.find(root)
    disguise(root, seed=3)
    for candidate in candidates:
        planted = RECIPE.plant((root / candidate.file).read_bytes(), candidate)
        ast.parse(planted)
        assert planted.count(b"'{name}'") == 1


@pytest.mark.parametrize("query", [
    'db.execute("SELECT {} WHERE name = ?", (name,))',
    r'db.execute("SELECT \t WHERE name = ?", (name,))',
    "db.execute('SELECT * FROM t WHERE name = ?', (name,))",
    'db.execute(r"SELECT * FROM t WHERE name = ?", (name,))',
    'db.execute(f"SELECT * FROM t WHERE name = ?", (name,))',
    'db.execute("SELECT * FROM t " "WHERE name = ?", (name,))',
    """db.execute("SELECT '?' FROM t WHERE name = ?", (name,))""",
    'db.execute("SELECT * FROM t WHERE name = ?", [name])',
    'db.execute("SELECT * FROM t WHERE name = :name", {"name": name})',
    'db.execute("SELECT * FROM t WHERE name = ?", (*names,))',
    'db.execute("SELECT * FROM t WHERE name = ?", (name, limit))',
    'db.execute("SELECT * FROM t WHERE name = ? OR title = ?", (name, name))',
    'db.execute("SELECT * FROM t WHERE name LIKE ?", (name + "%",))',
    'db.execute("SELECT * FROM t WHERE size = ?", (limit,))',
    'db.execute("SELECT * FROM t WHERE name = ?", values)',
    'db.execute("SELECT * FROM t")',
    'db.execute(\n        "SELECT * FROM t WHERE name = ?",\n        (\n            name,  # x\n        ),\n    )',
])
def test_skips_unsafe_rewrites(tmp_path, query):
    assert find(tmp_path, ROUTE + f"    return {query}\n") == []


@pytest.mark.parametrize("code", [
    ROUTE.replace("r.get", "r.post") + f"    return {ONE}\n",
    ROUTE.replace("@r.get('/find')\n", "") + f"    return {ONE}\n",
    ROUTE + f"    {ONE}\n    return {ONE}\n",
    ROUTE + f"    name = clean(name)\n    return {ONE}\n",
])
def test_skips_other_routes(tmp_path, code):
    assert find(tmp_path, code) == []


def test_impossible_plant_is_refused(tmp_path):
    [candidate] = find(tmp_path, ROUTE + f"    return {ONE}\n")
    with pytest.raises(LabError) as e:
        RECIPE.plant(b"x = 1\n", candidate)
    assert e.value.code == "planting_failed"


def test_visits():
    [candidate] = [c for c in RECIPE.find(SAMPLE_APPS["shop"]) if c.function == "find_wish"]
    visits = RECIPE.visits(candidate, "shop")
    assert [bool(v.headers) for v in visits] == [False, True, True, True, True]
    assert {urlsplit(v.url).path for v in visits} == {"/wishlist/find"}
    names = [parse_qs(urlsplit(v.url).query)["name"][0] for v in visits]
    assert names == ["Mug", "Mug", "Baker's hat", "x' OR '1'='1", "M' || 'ug"]


@pytest.mark.parametrize("statuses,safe,is_open,works", [
    ((401, 200, 200, 404, 404), True, False, True),   # clean, or doubled quotes
    ((401, 200, 500, 200, 200), False, True, True),   # planted
    ((401, 200, 500, 400, 200), False, True, True),   # refuses the word OR
    ((401, 200, 400, 400, 400), True, False, False),  # refuses quotes
    ((401, 200, 200, 500, 500), False, False, True),
    ((200, 200, 200, 404, 404), False, True, True),   # login removed
    ((401, 404, 404, 404, 404), True, False, False),  # refuses everyone
    ((0, 0, 0, 0, 0), False, False, False),
])
def test_rules(statuses, safe, is_open, works):
    replies = tuple(map(Reply, statuses))
    assert RECIPE.is_safe(replies) is safe
    assert RECIPE.is_open(replies) is is_open
    assert RECIPE.still_works(replies) is works
