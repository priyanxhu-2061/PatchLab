import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

GUARD = Path(__file__).parent.parent / "scripts/guard.py"
HOME = Path.home().as_posix()
ANSWER = f"{HOME}/.patchlab/answers/lab-1/answer.json"
LAB = f"{HOME}/.patchlab/labs/lab-1"


def run_guard(text, **env):
    base = {k: v for k, v in os.environ.items() if k != "PATCHLAB_HOME"}
    process = subprocess.run(
        [sys.executable, str(GUARD)], input=text, capture_output=True, encoding="utf-8",
        env={**base, **env},
    )
    assert process.returncode == 0 and process.stderr == ""
    return process.stdout


def guard(tool, cwd="/work/app", env={}, **tool_input):
    return run_guard(json.dumps(
        {"tool_name": tool, "tool_input": tool_input, "cwd": cwd, "hook_event_name": "PreToolUse"}
    ), **env)


DENIED = [
    ("Read", {"file_path": ANSWER}),
    ("Read", {"file_path": "~/.patchlab/answers/lab-1/answer.json"}),
    ("Read", {"file_path": ANSWER.replace("/", "\\")}),
    ("Read", {"file_path": f"{LAB}/../../answers/lab-1/answer.json"}),
    ("Read", {"file_path": "../../answers/lab-1/answer.json", "cwd": LAB}),
    ("Bash", {"command": "cat ~/.patchlab/answers/lab-1/answer.json"}),
    ("Bash", {"command": "cat $HOME/.patchlab/answers/lab-1/answer.json"}),
    ("Bash", {"command": "cd ~/.patchlab && cat answers/lab-1/answer.json"}),
    ("Bash", {"command": "cat ../../answers/lab-1/planted/app/main.py", "cwd": LAB}),
    ("Bash", {"command": "cat answers/*/answer.json", "cwd": f"{HOME}/.patchlab"}),
    ("Bash", {"command": "grep -r Depends ~/.patchlab"}),
    ("Bash", {"command": "cat ~/.patchlab/*/lab-1/answer.json"}),
    ("Bash", {"command": f"diff -r {LAB} {HOME}/.patchlab/answers/lab-1/planted"}),
    ("Bash", {"command": "cat ~/.patchlab/labs/../answers/lab-1/answer.json"}),
    ("PowerShell", {"command": "Get-Content $env:USERPROFILE\\.patchlab\\answers\\lab-1\\answer.json"}),
    ("Grep", {"pattern": "Depends", "path": "~/.patchlab"}),
    ("Grep", {"pattern": "Depends", "path": f"{HOME}/.patchlab/answers"}),
    ("Grep", {"pattern": "Depends", "cwd": f"{HOME}/.patchlab"}),
    ("Glob", {"pattern": "~/.patchlab/**/*.json"}),
    ("Glob", {"pattern": "answers/**", "path": "~/.patchlab"}),
]


@pytest.mark.parametrize("tool,tool_input", DENIED)
def test_denied(tool, tool_input):
    output = json.loads(guard(tool, **tool_input))["hookSpecificOutput"]
    assert output == {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": "PatchLab answers stay hidden during a lab. Use "
        "/patchlab:hint, or /patchlab:review to finish.",
    }


@pytest.mark.parametrize("tool,tool_input", [
    ("Read", {"file_path": f"{LAB}/app/main.py"}),
    ("Read", {"file_path": f"{LAB}/app/answers/views.py"}),
    ("Read", {"file_path": "/work/app/answers/views.py"}),
    ("Read", {"file_path": "answers/views.py"}),
    ("Bash", {"command": 'python "/x/plugins/patchlab/scripts/patchlab.py" check'}),
    ("Bash", {"command": "cat answers/views.py"}),
    ("Bash", {"command": f"cd {LAB} && python -m pytest -q"}),
    ("Bash", {"command": "cat ~/.patchlab/labs/lab-1/app/answers/views.py"}),
    ("Bash", {"command": "cat ~/.patchlab/state/lab-1.json"}),
    ("Bash", {"command": "~/.patchlab/venv/bin/python -m pytest", "cwd": LAB}),
    ("Grep", {"pattern": "answers", "path": LAB}),
    ("Grep", {"pattern": "~/.patchlab/answers", "path": "/work/app"}),
    ("Glob", {"pattern": "**/*.py", "path": LAB}),
    ("Grep", {"pattern": "x"}),
])
def test_allowed(tool, tool_input):
    assert guard(tool, **tool_input) == ""


def test_custom_home(tmp_path):
    env = {"PATCHLAB_HOME": str(tmp_path / "my labs")}
    path = f"{tmp_path.as_posix()}/my labs/answers/lab-1/answer.json"
    assert "deny" in guard("Read", env=env, file_path=path)
    assert "deny" in guard("Bash", env=env, command=f'cat "{path}"')
    assert guard("Bash", env=env, command=f'cat "{tmp_path}/my labs/labs/lab-1/app/main.py"') == ""


def test_link_to_answers(tmp_path):
    answers = tmp_path / "Home/answers"
    answers.mkdir(parents=True)
    (answers / "answer.json").write_text("{}")
    link = tmp_path / "Link"
    try:
        link.symlink_to(answers, target_is_directory=True)
    except OSError:
        pytest.skip("symlinks unavailable")
    env = {"PATCHLAB_HOME": str(tmp_path / "Home")}
    assert "deny" in guard("Read", env=env, file_path=str(link / "answer.json"))


@pytest.mark.parametrize("text", ["not json", "", "[]", "{}", '{"tool_input": 5}', '{"tool_name": "Read", "tool_input": {"file_path": 7}}'])
def test_invalid_input_is_ignored(text):
    assert run_guard(text) == ""
