from pathlib import Path

import pytest

SKILLS = Path(__file__).parent.parent / "skills"
NAMES = ["start", "hint", "check", "review", "scan"]


def read(name):
    """The front matter as a dict, and the instructions."""
    _, front, body = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8").split("---\n", 2)
    return dict(line.split(": ", 1) for line in front.strip().splitlines()), body


def test_there_are_no_other_skills():
    assert sorted(p.parent.name for p in SKILLS.glob("*/SKILL.md")) == sorted(NAMES)


@pytest.mark.parametrize("name", NAMES)
def test_skill(name):
    front, body = read(name)
    assert front["name"] == name
    assert front["description"]
    assert front["disable-model-invocation"] == "true"
    assert f'python "${{CLAUDE_PLUGIN_ROOT}}/scripts/patchlab.py" {name}' in body


def test_start_has_argument_hint():
    assert read("start")[0]["argument-hint"] == '"[shop, clinic, school or project folder] [easy, medium or hard]"'


def test_review_ends_honestly():
    _, body = read("review")
    assert "You fixed the planted bug. This does not mean your project is secure." in body
    assert "You reviewed the planted bug." in body


def test_scan_is_careful():
    front, body = read("scan")
    assert front["argument-hint"] == '"[project folder]"'
    assert "possible problem" in body and "permission" in body
