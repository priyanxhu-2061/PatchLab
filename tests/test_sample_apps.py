import pytest
from conftest import PYTHON
from test_create_lab import command

from plab.lab import SAMPLE_APPS
from plab.recipes import RECIPES
from plab.runner import run_project_tests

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
    assert result["candidates"] == result["valid"] >= 4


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
