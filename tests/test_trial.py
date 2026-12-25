import json

from conftest import PYTHON
from test_create_lab import command, files_in

from plab.workspace import fingerprint


def test_trial_continues_after_one_failure(sample, tmp_path, home):
    empty = tmp_path / "empty"
    empty.mkdir()
    before = fingerprint(sample)
    code, output = command("trial", empty, sample, "--python", PYTHON)
    assert code == 0
    failed, worked = output["projects"]
    assert set(worked) == {"project", "candidates", "valid", "rejected", "error", "error_message"}
    assert (failed["project"], failed["error"], failed["valid"]) == ("empty", "no_matching_code", 0)
    assert failed["error_message"]
    assert worked["error"] is None and worked["candidates"] == 3 and worked["valid"] == 3
    assert worked["rejected"] == {}
    assert str(tmp_path) not in json.dumps(output)
    assert files_in(home) == []
    assert fingerprint(sample) == before


def test_trial_counts_rejections(sample):
    # An extra login check that lets everyone in: a real problem, but the trial goes on.
    (sample / "app/routers/open.py").write_text(
        "from fastapi import APIRouter, Depends, HTTPException\nrouter = APIRouter()\n"
        "def broken_check():\n    if False:\n        raise HTTPException(401)\n"
        "@router.get('/open', dependencies=[Depends(broken_check)])\ndef open_route():\n    return 1\n"
    )
    main = sample / "app/main.py"
    main.write_text(main.read_text() + (
        "\nfrom app.routers import open as open_routes\napp.include_router(open_routes.router)\n"
    ))
    (sample / "tests/test_login.py").write_text(
        "from fastapi.testclient import TestClient\nfrom app.main import app\n"
        "def test_login():\n    assert TestClient(app).get('/reports/export').status_code == 401\n"
    )
    _, output = command("trial", sample, "--python", PYTHON)
    [result] = output["projects"]
    assert (result["candidates"], result["valid"], result["error"]) == (4, 2, None)
    assert result["rejected"] == {"original_unprotected": 1, "project_tests_catch_bug": 1}
