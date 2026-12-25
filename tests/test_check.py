import json
import re
import shutil
from pathlib import Path

import pytest
from conftest import PYTHON, SAMPLE_APP
from test_create_lab import command

from plab import lab, store
from plab.errors import LabError
from plab.lab import SAMPLE_APPS, check, create_lab, hint, review
from plab.workspace import copy_project

PLANTED = '@router.get("/summary")'
FIXED = '@router.get("/summary", dependencies=[Depends(require_user)])'
SECRETS = ["report_summary", "/reports/summary", "reports.py"]


FIRST = (
    "report_summary", "get_order", "find_wish", "get_receipt", "update_profile", "browser_user",
)


def summary_first(items):
    items.sort(key=lambda item: item[1].function not in FIRST)


@pytest.fixture(scope="session")
def lab_homes(tmp_path_factory):
    """One lab for the sample app with its tests, and one without. Tests copy them."""
    homes = {}
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(lab.random, "shuffle", summary_first)
        for name in ["with_tests", "without_tests"]:
            project = tmp_path_factory.mktemp(name) / "shop"
            copy_project(SAMPLE_APP, project)
            if name == "without_tests":
                shutil.rmtree(project / "tests")
            homes[name] = tmp_path_factory.mktemp(name + "_home") / "home"
            patch.setenv("PATCHLAB_HOME", str(homes[name]))
            create_lab(project, PYTHON, None)
        homes["owner"] = tmp_path_factory.mktemp("owner_home") / "home"
        patch.setenv("PATCHLAB_HOME", str(homes["owner"]))
        create_lab(SAMPLE_APPS["shop"], PYTHON, "missing-owner-check")
        homes["sql"] = tmp_path_factory.mktemp("sql_home") / "home"
        patch.setenv("PATCHLAB_HOME", str(homes["sql"]))
        create_lab(SAMPLE_APPS["shop"], PYTHON, "raw-sql-query")
        homes["error"] = tmp_path_factory.mktemp("error_home") / "home"
        patch.setenv("PATCHLAB_HOME", str(homes["error"]))
        create_lab(SAMPLE_APPS["shop"], PYTHON, "leaking-error")
        homes["field"] = tmp_path_factory.mktemp("field_home") / "home"
        patch.setenv("PATCHLAB_HOME", str(homes["field"]))
        create_lab(SAMPLE_APPS["shop"], PYTHON, "unprotected-field")
        homes["login"] = tmp_path_factory.mktemp("login_home") / "home"
        patch.setenv("PATCHLAB_HOME", str(homes["login"]))
        create_lab(SAMPLE_APPS["shop"], PYTHON, "expired-login")
    return homes


def open_lab(source, home):
    shutil.copytree(source, home)
    state = store.latest_lab()
    state.folder = str(store.lab_folder(state.lab_id))
    store.save_state(state)
    return Path(state.folder)


@pytest.fixture
def folder(lab_homes, home):
    return open_lab(lab_homes["with_tests"], home)


def edit(folder, old, new, file="app/routers/reports.py"):
    path = folder / file
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1
    path.write_text(text.replace(old, new), encoding="utf-8")


def test_unchanged_lab_is_not_fixed(folder):
    result = check()
    assert set(result) == {"ok", "verdict", "app_message", "changes"}
    assert (result["ok"], result["verdict"], result["changes"]) == (True, "not_fixed", "")
    assert store.latest_lab().status == "active"


def test_state_from_first_release_is_readable(folder, home):
    file = home / "state/lab-1.json"
    state = json.loads(file.read_text())
    del state["sample"]
    file.write_text(json.dumps(state))
    assert check()["verdict"] == "not_fixed"


def test_error_message_is_shown_without_a_path(folder, home):
    file = home / "answers/lab-1/answer.json"
    answer = json.loads(file.read_text())
    file.write_text(json.dumps({**answer, "path": ""}))
    main = folder / "app/main.py"
    main.write_text("import missing_module\n" + main.read_text())
    result = check()
    assert result["verdict"] == "app_broken"
    assert "missing_module" in result["app_message"]


def test_correct_fix_passes(folder):
    edit(folder, PLANTED, FIXED)
    result = check()
    assert result["verdict"] == "passed"
    assert f"+{FIXED}" in result["changes"] and f"-{PLANTED}" in result["changes"]
    assert store.latest_lab().status == "passed"


def test_different_correct_fix_passes(folder):
    edit(folder, "def report_summary():", "def report_summary(user: dict = Depends(require_user)):")
    assert check()["verdict"] == "passed"


def test_renamed_function_can_pass(folder):
    edit(folder, "def report_summary():", "def summary(user: dict = Depends(require_user)):")
    assert check()["verdict"] == "passed"


def test_undoing_a_fix_reopens_the_lab(folder):
    edit(folder, PLANTED, FIXED)
    check()
    edit(folder, FIXED, PLANTED)
    assert check()["verdict"] == "not_fixed"
    assert store.latest_lab().status == "active"


def test_deleted_route_is_app_broken(folder):
    edit(folder, PLANTED + "\n", "")
    assert check()["verdict"] == "app_broken"


def test_blocking_everyone_is_app_broken(folder):
    edit(folder, "def report_summary():", "def report_summary():\n    raise HTTPException(401)")
    edit(folder, "import APIRouter, Depends", "import APIRouter, Depends, HTTPException")
    assert check()["verdict"] == "app_broken"


def test_wrong_dependency_is_not_fixed(folder):
    edit(folder, PLANTED, (
        "def checks_nothing():\n    return True\n\n\n"
        '@router.get("/summary", dependencies=[Depends(checks_nothing)])'
    ))
    assert check()["verdict"] == "not_fixed"


def test_syntax_error_is_app_broken(folder):
    edit(folder, "def report_summary():", "def report_summary(:")
    result = check()
    assert result["verdict"] == "app_broken" and result["app_message"]


def test_removed_tests_are_app_broken(folder):
    edit(folder, PLANTED, FIXED)
    shutil.rmtree(folder / "tests")
    assert check()["verdict"] == "app_broken"


def test_no_project_tests_needs_review(lab_homes, home):
    folder = open_lab(lab_homes["without_tests"], home)
    assert check()["verdict"] == "not_fixed"
    edit(folder, PLANTED, FIXED)
    assert check()["verdict"] == "needs_review"
    assert store.latest_lab().status == "needs_review"


@pytest.mark.parametrize("old,new", [
    ("x", None),  # nothing changed
    (PLANTED + "\n", ""),
    ("def report_summary():", "def report_summary():\n    raise ValueError('/reports/summary')"),
    ("def report_summary():", "report_summary()\ndef report_summary():"),
])
def test_check_does_not_name_the_route(folder, old, new):
    if new is not None:
        edit(folder, old, new)
    message = check()["app_message"]
    assert message
    for secret in SECRETS:
        assert secret not in message


def test_check_never_changes_the_students_files(folder):
    edit(folder, PLANTED, FIXED)
    before = {p: p.read_bytes() for p in folder.rglob("*.*") if p.is_file()}
    check()
    assert {p: p.read_bytes() for p in folder.rglob("*.*") if p.is_file()} == before


def test_new_and_deleted_files_are_in_changes(folder):
    (folder / "app/extra.py").write_text("x = 1\n")
    (folder / "app/routers/orders.py").unlink()
    changes = check()["changes"]
    assert "+x = 1" in changes and "-def list_orders" in changes


def test_review_is_locked(folder):
    with pytest.raises(LabError) as e:
        review()
    assert e.value.code == "lab_not_finished"
    result = review(give_up=True)
    assert set(result) == {
        "ok", "status", "title", "owasp", "file", "function", "original", "planted", "changes",
        "lesson", "prevention",
    }
    assert result["function"] == "report_summary" and result["status"] == "given_up"
    assert FIXED in result["original"] and PLANTED in result["planted"]
    assert store.latest_lab().status == "given_up"


def test_review_after_passing(folder):
    edit(folder, PLANTED, FIXED)
    check()
    result = review(give_up=True)
    assert result["status"] == "passed" and FIXED in result["changes"]


def test_giving_up_is_final(folder):
    review(give_up=True)
    edit(folder, PLANTED, FIXED)
    assert check()["verdict"] == "passed"
    assert store.latest_lab().status == "given_up"


def test_hints_advance_and_stop_at_three(folder):
    hints = [hint() for _ in range(4)]
    assert [h["number"] for h in hints] == [1, 2, 3, 3]
    assert all(h["ok"] and h["of"] == 3 for h in hints)
    assert '"routers"' in hints[0]["hint"] and "reports.py" not in hints[0]["hint"]
    # The file may hold only one route, so the hint must also point to the others.
    assert hints[1]["hint"] == (
        "Compare the routes in app/routers/reports.py with the other routes in the app. "
        "One is treated differently."
    )
    assert hints[2] == hints[3]
    assert store.latest_lab().hints_used == 3
    for text in [h["hint"] for h in hints]:
        assert "report_summary" not in text and "/reports/summary" not in text


def test_command_line(folder):
    assert command("hint")[1]["number"] == 1
    assert command("check", "--lab", "lab-1")[1]["verdict"] == "not_fixed"
    code, output = command("review")
    assert code == 1 and output["code"] == "lab_not_finished"
    assert command("review", "--give-up")[1]["function"] == "report_summary"
    assert command("hint", "--lab", "lab-7")[1]["code"] == "no_lab"
    assert json.dumps(output)


# --- A missing owner check ---

FOUND = 'def get_order(order_id: int, user: dict = Depends(require_user)):\n'
OWNER_FIX = """\
    if find_record(ORDERS, order_id) and find_record(ORDERS, order_id)["owner"] != user["name"]:
        raise HTTPException(status_code={})
"""


@pytest.fixture
def owner_lab(lab_homes, home):
    return open_lab(lab_homes["owner"], home)


def edit_order(folder, new):
    edit(folder, FOUND, new, file="app/routers/orders.py")


def test_unchanged_owner_lab_is_not_fixed(owner_lab):
    result = check()
    assert result["verdict"] == "not_fixed"
    assert result["app_message"] == "The app works, but a user can still open someone else's record."


@pytest.mark.parametrize("status", [403, 404])
def test_owner_fix_passes(owner_lab, status):
    edit_order(owner_lab, FOUND + OWNER_FIX.format(status))
    assert check()["verdict"] == "passed"


def test_locking_out_the_owner_is_app_broken(owner_lab, monkeypatch):
    edit_order(owner_lab, FOUND + "    raise HTTPException(status_code=404)\n")
    assert check()["verdict"] == "app_broken"
    # PatchLab must notice this by itself, even if the app's own tests do not.
    monkeypatch.setattr(lab, "run_project_tests", lambda *_: lab.TestResult("passed", ""))
    result = check()
    assert result["verdict"] == "app_broken"
    assert result["app_message"] == (
        "The app starts, but a user can no longer open their own record."
    )


def test_removed_login_is_not_fixed(owner_lab):
    edit_order(owner_lab, (
        "def get_order(order_id: int):\n    if order_id == 3:\n"
        "        raise HTTPException(status_code=404)\n"
    ))
    assert check()["verdict"] == "not_fixed"


def test_review_explains_owner_check(owner_lab):
    result = review(give_up=True)
    assert result["function"] == "get_order" and "CWE-639" in result["owasp"]
    assert '["owner"] != user["name"]' in result["original"]
    assert "!=" not in result["planted"]


# --- A query built from raw text ---

SEARCH = 'def find_wish(name: str, user: dict = Depends(require_user)):\n'
RAW = """f"SELECT id, name FROM wishes WHERE owner = ? AND name = '{name}'", (user["name"],)"""
SAFE = """"SELECT id, name FROM wishes WHERE owner = ? AND name = ?", (user["name"], name)"""


@pytest.fixture
def sql_lab(lab_homes, home):
    return open_lab(lab_homes["sql"], home)


def edit_search(folder, new, old=SEARCH):
    edit(folder, old, new, file="app/routers/search.py")


def test_parameters_pass(sql_lab):
    edit_search(sql_lab, SAFE, old=RAW)
    assert check()["verdict"] == "passed"


def test_unchanged_query_is_not_fixed(sql_lab):
    result = check()
    assert result["verdict"] == "not_fixed"
    assert result["app_message"] == (
        "The app works, but text from a visitor can still change what a search does."
    )


def test_refusing_a_keyword_is_not_fixed(sql_lab):
    edit_search(sql_lab, SEARCH + (
        "    if ' OR ' in name.upper():\n        raise HTTPException(status_code=400)\n"
    ))
    assert check()["verdict"] == "not_fixed"


def test_refusing_quotes_is_app_broken(sql_lab):
    edit_search(sql_lab, SEARCH + (
        "    if \"'\" in name:\n        raise HTTPException(status_code=400)\n"
    ))
    result = check()
    assert result["verdict"] == "app_broken"
    assert "Names can contain an apostrophe" in result["app_message"]


def test_doubled_quotes_pass(sql_lab):
    edit_search(sql_lab, SEARCH + "    name = name.replace(\"'\", \"''\")\n")
    assert check()["verdict"] == "passed"


def test_review_explains_parameters(sql_lab):
    result = review(give_up=True)
    assert result["function"] == "find_wish" and "CWE-89" in result["owasp"]
    assert RAW in result["planted"] and SAFE in result["original"]
    assert "doubling quotes is easy to get wrong" in result["prevention"]


# --- An error message that reveals internal details ---

LEAK = "detail=str(error)"


@pytest.fixture
def error_lab(lab_homes, home):
    return open_lab(lab_homes["error"], home)


def edit_receipts(folder, old, new):
    edit(folder, old, new, file="app/routers/documents.py")


def test_own_message_passes(error_lab):
    edit_receipts(error_lab, LEAK, 'detail="Please try again later"')
    assert check()["verdict"] == "passed"


def test_unchanged_error_is_not_fixed(error_lab):
    result = check()
    assert result["verdict"] == "not_fixed"
    assert result["app_message"] == (
        "The app works, but an error message still tells visitors about the inside of the app."
    )


def test_error_class_is_not_fixed(error_lab):
    edit_receipts(error_lab, LEAK, "detail=type(error).__name__")
    assert check()["verdict"] == "not_fixed"


def test_removed_handler_is_app_broken(error_lab, monkeypatch):
    edit_receipts(error_lab, "except OSError as error", "except ZeroDivisionError as error")
    assert check()["verdict"] == "app_broken"
    # PatchLab must notice this by itself, even if the app's own tests do not.
    monkeypatch.setattr(lab, "run_project_tests", lambda *_: lab.TestResult("passed", ""))
    result = check()
    assert result["verdict"] == "app_broken"
    assert "a failure is no longer handled" in result["app_message"]


def test_review_explains_leak(error_lab):
    result = review(give_up=True)
    assert result["function"] == "get_receipt" and "CWE-209" in result["owasp"]
    assert LEAK in result["planted"] and LEAK not in result["original"]


# --- A user can set protected fields ---

# The other PATCH routes still have an include, so this text is only in the planted route.
OPEN = "changes.model_dump(exclude_unset=True)"
CREDIT = "    credit: int | None = None\n"


@pytest.fixture
def field_lab(lab_homes, home):
    return open_lab(lab_homes["field"], home)


def edit_pages(folder, old, new):
    edit(folder, old, new, file="app/routers/pages.py")


def test_allowed_fields_pass(field_lab):
    edit_pages(field_lab, OPEN, 'changes.model_dump(include={"city", "phone"}, exclude_unset=True)')
    assert check()["verdict"] == "passed"


def test_unprotected_field_is_not_fixed(field_lab):
    result = check()
    assert result["verdict"] == "not_fixed"
    assert result["app_message"] == (
        "The app works, but a user can still set a field that only staff should control."
    )


def test_blocking_one_field_is_not_fixed(field_lab):
    edit_pages(field_lab, OPEN, 'changes.model_dump(exclude={"role"}, exclude_unset=True)')
    assert check()["verdict"] == "not_fixed"


def test_refusing_extra_fields_passes(field_lab):
    edit_pages(field_lab, "    role: str | None = None\n" + CREDIT, (
        '    model_config = {"extra": "forbid"}\n'
    ))
    assert check()["verdict"] == "passed"


def test_saving_nothing_is_app_broken(field_lab, monkeypatch):
    edit_pages(field_lab, OPEN, "changes.model_dump(include=set())")
    assert check()["verdict"] == "app_broken"
    # PatchLab must notice this by itself, even if the app's own tests do not.
    monkeypatch.setattr(lab, "run_project_tests", lambda *_: lab.TestResult("passed", ""))
    result = check()
    assert result["verdict"] == "app_broken"
    assert "no longer save an ordinary change" in result["app_message"]


def test_hiding_the_fields_is_app_broken(field_lab):
    edit_pages(field_lab, "    return own_page(PROFILES, user[\"name\"])\n", (
        "    page = own_page(PROFILES, user[\"name\"])\n"
        "    return {\"city\": page[\"city\"], \"phone\": page[\"phone\"]}\n"
    ))
    assert check()["verdict"] == "app_broken"


def test_two_checks_agree(field_lab):
    assert check()["verdict"] == check()["verdict"] == "not_fixed"


def test_review_explains_allowed_fields(field_lab):
    result = review(give_up=True)
    assert result["function"] == "update_profile" and "CWE-915" in result["owasp"]
    assert OPEN in result["planted"] and "include=" in result["original"]
    assert "Listing the forbidden fields is weaker" in result["prevention"]


# --- An expired login is still accepted ---

LOGIN = 'def browser_user(x_session: str = Header(default="")) -> dict:\n'
TIME_CHECK = """\
    known = read_token(x_session, "browser")
    if known is not None and known["expires"] {} time.time():
        raise HTTPException(status_code=401, detail="Please log in again")
"""
SHARED = 'return data if data["kind"] == kind else None'


@pytest.fixture
def login_lab(lab_homes, home):
    return open_lab(lab_homes["login"], home)


def edit_sessions(folder, old, new):
    # Disguise renames some variables at random, such as data to data_value. Undo that first, so
    # that the text to replace is always there.
    file = folder / "app/sessions.py"
    file.write_text(re.sub(r"_value\b", "", file.read_text(encoding="utf-8")), encoding="utf-8")
    edit(folder, old, new, file="app/sessions.py")


def test_time_check_passes(login_lab):
    edit_sessions(login_lab, LOGIN, LOGIN + TIME_CHECK.format("<="))
    assert check()["verdict"] == "passed"


def test_time_check_in_shared_function_passes(login_lab):
    edit_sessions(login_lab, SHARED, (
        'return data if data["kind"] == kind and data["expires"] > time.time() else None'
    ))
    assert check()["verdict"] == "passed"


def test_missing_time_check_is_not_fixed(login_lab):
    result = check()
    assert result["verdict"] == "not_fixed"
    assert result["app_message"] == (
        "The app works, but a login that should be refused still gets in."
    )


def test_reversed_time_check_is_app_broken(login_lab, monkeypatch):
    edit_sessions(login_lab, LOGIN, LOGIN + TIME_CHECK.format(">"))
    assert check()["verdict"] == "app_broken"
    # PatchLab must notice this by itself, even if the app's own tests do not.
    monkeypatch.setattr(lab, "run_project_tests", lambda *_: lab.TestResult("passed", ""))
    result = check()
    assert result["verdict"] == "app_broken"
    assert "a good login can no longer get in" in result["app_message"]


def test_removed_signature_check_is_not_fixed(login_lab, monkeypatch):
    edit_sessions(login_lab, LOGIN, LOGIN + TIME_CHECK.format("<="))
    edit_sessions(login_lab, "if not hmac.compare_digest(signature.encode(), sign(text).encode()):", (
        "if not signature:"
    ))
    # The app's own tests notice a forged login too. PatchLab must not depend on that.
    monkeypatch.setattr(lab, "run_project_tests", lambda *_: lab.TestResult("passed", ""))
    assert check()["verdict"] == "not_fixed"


def test_review_explains_expired_login(login_lab):
    result = review(give_up=True)
    assert result["function"] == "browser_user" and "CWE-613" in result["owasp"]
    assert "time.time()" in result["original"] and "time.time()" not in result["planted"]
