# PatchLab First Release Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (recommended) or superpowers:subagent-driven-development to implement this plan task-by-task. If Superpowers is not installed, do the tasks in order and tick each box. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build PatchLab 0.1.0, a Claude Code plugin that plants one missing-login-check bug in a private copy of a sample app or the user's own FastAPI project, then coaches the user to find it, fix it and prove the fix. A read-only scan also points out possible missing login checks in the user's own code.

**Architecture:** A Python command-line script copies the project, plants the bug from a fixed recipe, runs the checks and stores lab state. Five skills call the script and present its JSON output. A hook stops Claude from opening answer files. No server and no planting by Claude.

**Tech Stack:** Python 3.10+ (standard library only for the plugin), pytest for the plugin's own tests, FastAPI for the sample apps, Claude Code skills and hooks.

**Spec:** `DESIGN.md`

## Global Constraints

- Plugin name: `patchlab`. Version: `0.1.0`. License: MIT. Author: Priyanshu Verma.
- Commands: `/patchlab:start`, `/patchlab:hint`, `/patchlab:check`, `/patchlab:review`, `/patchlab:scan`.
- Never write to, install into or delete from the user's original project.
- Plugin scripts import only the Python standard library. `probe.py` is the one exception: it runs with the target project's Python and may import FastAPI.
- Must work on Windows, macOS and Linux. Use `pathlib`, never shell strings, and pass commands to `subprocess.run` as lists.
- All labs live under `~/.patchlab/`. Tests override this with the `PATCHLAB_HOME` environment variable.
- Every command prints one JSON object to stdout. Success: `{"ok": true, ...}`, exit 0. Expected failure: `{"ok": false, "code": "...", "message": "..."}`, exit 1.
- Output from `start`, `hint` and `check` never contains the planted route, function name, line number or original code. Hint 2 may name the file.
- `scan` only reads files. It never runs the project, changes it or contacts a network address.
- Defensive use only: send probe requests to the in-process test client, never to a network address.
- Every lab copy says: "This lab contains a deliberate bug. Do not deploy it."

## Facts already checked

A small prototype was run with Python 3.13, FastAPI 0.168.4 and Claude Code 2.1.358. Rely on these results:

- Included routers appear in `app.routes` as one `_IncludedRouter` entry with no path. **Do not use `app.routes` to find a route.** Use `app.openapi()["paths"]` and match the default `operationId`:
  `re.sub(r"\W", "_", f"{function_name}{path}") + "_" + method`
- A login dependency returns 401 before path or body errors, so probes can use `1` for every path parameter.
- Removing `dependencies=[Depends(user)]` changed the result from 401 to 200, both without a token and with an invalid token.
- `AST` column offsets count UTF-8 bytes. Edit the encoded source, not the string.
- The manifest, marketplace file, skill frontmatter and hook format shown below passed `claude plugin validate --strict`.

Checked later: removing a login *parameter* works (Task 3). Three real projects were tried and none fit (Task 6, `TRIAL.md`).

## Review Focus

1. **An editable install imports the original project instead of the copy.** PatchLab must notice and stop. Test in Task 4.
2. **A project contains a hard-coded remote database address.** PatchLab must refuse before running any of its code. Test in Task 2.
3. **A student deletes the route to "fix" the bug.** The result must be `app_broken`, not `passed`. Test in Task 7.
4. **Folder names contain spaces or non-English letters.** Everything must still work. Test in Task 2.
5. **Source files use Windows line endings or non-English text.** Only the planted code may change. Test in Task 3.

## File Structure

```text
patchlab/
├── .claude-plugin/plugin.json, marketplace.json
├── hooks/hooks.json
├── skills/start|hint|check|review|scan/SKILL.md
├── scripts/
│   ├── patchlab.py            # command-line entry point only
│   ├── guard.py               # hook that protects answer files
│   ├── probe.py               # runs inside the target project's Python
│   └── plab/
│       ├── errors.py          # LabError
│       ├── workspace.py       # copy, fingerprint, safety scan
│       ├── store.py           # lab state and answers on disk
│       ├── runner.py          # safe environment, probes, project tests
│       ├── lab.py             # create, hint, check, review
│       ├── login.py           # recognizes login checks (Task 11)
│       ├── scan.py            # read-only scan (Task 11)
│       ├── disguise.py        # harmless edits that hide the bug from a diff
│       └── recipes/base.py, missing_login_check.py
├── sample_apps/               # shop, clinic and school, each with its own tests (Task 6A)
├── tests/                     # plugin tests
├── DESIGN.md, PLAN.md, README.md, LICENSE, TRIAL.md, .gitignore
└── pytest.ini                 # pythonpath = scripts, testpaths = tests
```

---

### Task 1: Plugin skeleton and sample app

**Files:**
- Create: `.claude-plugin/plugin.json`, `.gitignore`, `LICENSE`, `README.md`, `pytest.ini`
- Create: `sample_app/requirements.txt` (`fastapi`, `httpx`, `pytest`), `sample_app/app/__init__.py`, `main.py`, `auth.py`, `data.py`, `routers/__init__.py`, `routers/reports.py`, `routers/orders.py`, `routers/admin.py`
- Test: `sample_app/tests/test_app.py`

**Interfaces:**
- Produces: `app.main:app`; login functions `require_user` and `require_admin` in `app/auth.py`; at least three GET routes protected with `dependencies=[Depends(...)]`: `/reports/summary`, `/reports/export`, `/admin/audit-log`.

- [x] **Step 1:** Create `plugin.json`:

```json
{
  "name": "patchlab",
  "version": "0.1.0",
  "description": "Practice finding and fixing security bugs in a safe copy of your own FastAPI project",
  "author": { "name": "Priyanshu Verma" },
  "license": "MIT",
  "keywords": ["security", "education", "fastapi", "secure-coding"]
}
```

`.gitignore` covers `.venv/`, `venv/`, `__pycache__/`, `.pytest_cache/`, `.env`, `*.db`.

- [x] **Step 2:** Write the sample app's tests:

```python
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
ALICE = {"Authorization": "Bearer alice-token"}
ADMIN = {"Authorization": "Bearer admin-token"}

def test_user_sees_report_summary():
    assert client.get("/reports/summary", headers=ALICE).json() == {"orders": 3, "revenue": 4500}

def test_user_exports_report():
    assert client.get("/reports/export", headers=ALICE).status_code == 200

def test_user_sees_only_own_orders():
    owners = {o["owner"] for o in client.get("/orders", headers=ALICE).json()}
    assert owners == {"alice"}

def test_admin_reads_audit_log():
    assert client.get("/admin/audit-log", headers=ADMIN).status_code == 200

def test_health_is_public():
    assert client.get("/health").json() == {"status": "ok"}
```

Do not test that these routes reject anonymous users. A route whose own tests catch the planted bug is not usable for a lab.

- [x] **Step 3:** Create a development environment, install both `pytest` and the sample requirements, and run `python -m pytest tests` from inside `sample_app`. Expected: import failure for `app.main`.
- [x] **Step 4:** Implement the app with in-memory data. `require_user` raises `HTTPException(status_code=401)` for a missing or unknown token. `require_admin` depends on it and raises 403 for non-admins.
- [x] **Step 5:** Run the sample tests. Expected: 5 passed.
- [x] **Step 6:** Run `claude plugin validate .`. Expected: `Validation passed`. Commit: `add plugin skeleton and sample app`.

---

### Task 2: Safe project copy

**Files:**
- Create: `scripts/plab/__init__.py`, `scripts/plab/errors.py`, `scripts/plab/workspace.py`
- Test: `tests/test_workspace.py`

**Interfaces:**
- Produces:
  - `class LabError(Exception)` with `code: str` and `message: str`
  - `fingerprint(root: Path) -> str` (SHA-256 of sorted relative paths and contents, using the same exclusions as the copy)
  - `scan_for_remote_databases(root: Path) -> None` (raises `LabError("remote_database", ...)`)
  - `copy_project(source: Path, dest: Path) -> None`

- [x] **Step 1:** Write failing tests:

```python
@pytest.fixture
def project(tmp_path):
    root = tmp_path / "मेरो project"          # space and non-English letters
    (root / "app").mkdir(parents=True)
    (root / "app/main.py").write_text("x = 1\n", encoding="utf-8")
    for name in [".env", ".env.local", "server.pem", "id_rsa", "data.sqlite3"]:
        (root / name).write_text("secret", encoding="utf-8")
    (root / ".env.example").write_text("SECRET_KEY=change-me\n", encoding="utf-8")
    (root / ".git").mkdir(); (root / ".git/config").write_text("x")
    (root / ".venv").mkdir(); (root / ".venv/pyvenv.cfg").write_text("x")
    return root

def test_copy_leaves_out_secrets_and_keeps_code(project, tmp_path):
    dest = tmp_path / "lab"
    copy_project(project, dest)
    files = {p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file()}
    assert files == {"app/main.py", ".env.example"}

def test_copy_does_not_change_original(project, tmp_path):
    before = fingerprint(project)
    copy_project(project, tmp_path / "lab")
    assert fingerprint(project) == before

def test_symlinks_are_not_followed(project, tmp_path):
    outside = tmp_path / "outside.txt"; outside.write_text("private")
    try: (project / "link.txt").symlink_to(outside)
    except OSError: pytest.skip("symlinks unavailable")
    copy_project(project, tmp_path / "lab")
    assert not (tmp_path / "lab/link.txt").exists()

@pytest.mark.parametrize("url,blocked", [
    ("postgresql://u:p@db.example.com/app", True),
    ("mongodb+srv://u:p@cluster.mongodb.net", True),
    ("postgresql+asyncpg://u:p@localhost:5432/app", False),
    ("postgresql://u:p@db:5432/app", False),        # Docker service name
    ("sqlite:///./app.db", False),
])
def test_remote_database_is_refused(project, url, blocked):
    (project / "app/db.py").write_text(f'URL = "{url}"\n')
    if blocked:
        with pytest.raises(LabError) as e: scan_for_remote_databases(project)
        assert e.value.code == "remote_database" and "u:p" not in e.value.message
    else:
        scan_for_remote_databases(project)
```

- [x] **Step 2:** Run `python -m pytest tests/test_workspace.py -v`. Expected: import errors.
- [x] **Step 3:** Implement. Excluded folders: `.git .venv venv env node_modules __pycache__ .pytest_cache .mypy_cache dist build .idea .vscode .claude`. Excluded files: `.env`, `.env.*` except `.env.example`, `*.pem *.key *.p12 *.pfx id_rsa* id_ed25519* *.db *.sqlite *.sqlite3 *.log`. Skip symlinks and files over 5 MB. The database scan reads `.py`, `.toml`, `.ini`, `.yaml`, `.yml` and `.env.example`. It covers `postgres`, `postgresql`, `mysql`, `mariadb`, `mongodb` and `redis` addresses, and blocks any host that contains a dot except `127.0.0.1`.
- [x] **Step 4:** Run the tests. Expected: all pass. Commit: `add safe project copying`.

---

### Task 3: Missing-login-check recipe

**Files:**
- Create: `scripts/plab/recipes/__init__.py` (`RECIPES: dict[str, Recipe]`), `scripts/plab/recipes/base.py`, `scripts/plab/recipes/missing_login_check.py`
- Test: `tests/test_missing_login_check.py`

**Interfaces:**
- Produces, in `base.py`:

```python
@dataclass(frozen=True)
class Candidate:
    file: str            # POSIX path relative to the project
    function: str
    method: str          # "get"
    line: int
    form: str            # "decorator" or "parameter"
    check: str           # login function to remove; plant() sees only one file

class Recipe(Protocol):
    id: str; title: str; level: str; owasp: str
    briefing: str; hints: tuple[str, str, str]; lesson: str; prevention: str
    def find(self, root: Path) -> list[Candidate]: ...
    def plant(self, source: bytes, candidate: Candidate) -> bytes: ...
```

- `MissingLoginCheck` values: `id="missing-login-check"`, `level="easy"`, `owasp="A07:2025 Authentication Failures (CWE-306)"`, `briefing="A tester says they could read private information without logging in."`
- Hints, using `{area}` (parent folder name) and `{file}`:
  1. `Look at how the app decides who may call each route. The problem is somewhere in "{area}".`
  2. `Compare the routes in {file} with the other routes in the app. One is treated differently.`
  3. `A route is only protected if something checks the visitor before the function runs. Ask what runs first on each route.`

- [x] **Step 1:** Write failing tests for these cases:

| Test name | Input | Expected |
| --- | --- | --- |
| `test_finds_sample_app_routes` | `sample_app` | functions for summary, export and audit log |
| `test_plants_decorator_form` | `@r.get("/a", dependencies=[Depends(user)])` | exactly `@r.get("/a")` |
| `test_keeps_other_dependencies` | `dependencies=[Depends(rate_limit), Depends(user)]` | exactly `dependencies=[Depends(rate_limit)]` |
| `test_plants_parameter_form` | `def a(q: int, user: str = Depends(user)):` with `user` unused | exactly `def a(q: int):` |
| `test_plants_annotated_parameter` | `u: Annotated[str, Depends(user)]`, unused | parameter removed |
| `test_skips_used_parameter` | login parameter used in the body | no candidate |
| `test_ignores_non_login_dependency` | `Depends(get_db)` only | no candidate |
| `test_only_get_routes` | protected `@r.post` | no candidate |
| `test_changes_only_target_bytes` | CRLF file with Nepali comments before the route | every byte outside the removed text is identical |
| `test_result_is_valid_python` | every candidate in `sample_app` | `ast.parse` succeeds |

- [x] **Step 2:** Run them. Expected: fail.
- [x] **Step 3:** Implement with `ast`. A function counts as a login check when it raises `HTTPException` with 401 or 403 (number, `status_code=` or `status.HTTP_401_UNAUTHORIZED` / `HTTP_403_FORBIDDEN`), takes a `Depends` or `Security` on an object created from a `fastapi.security` class, or depends on another login function. Convert `ast` positions to byte offsets. Include the neighboring comma when removing an item. Skip files that do not parse. Skip test folders. If the planted result does not parse, raise `LabError("planting_failed", ...)`.
- [x] **Step 4:** Run the tests. Expected: all pass. Commit: `add missing login check recipe`.

---

### Task 4: Safe checks

**Files:**
- Create: `scripts/probe.py`, `scripts/plab/runner.py`
- Test: `tests/test_runner.py`

**Interfaces:**
- Consumes: `Candidate`, `LabError`
- Produces, in `runner.py`:

```python
@dataclass(frozen=True)
class ProbeResult:
    statuses: tuple[int, int]            # no token, invalid token
    routes: frozenset[tuple[str, str]]   # (method, path) from OpenAPI
    @property
    def protected(self) -> bool: ...     # both statuses are 401 or 403

@dataclass(frozen=True)
class TestResult:
    state: str    # "passed", "failed" or "none"
    output: str   # last 40 lines

def find_python(project: Path, override: Path | None) -> Path: ...
def find_app(root: Path) -> tuple[str, str]: ...        # ("app.main", "app")
def safe_env(root: Path, scratch: Path) -> dict[str, str]: ...
def probe(python: Path, root: Path, candidate: Candidate, scratch: Path) -> ProbeResult: ...
def run_project_tests(python: Path, root: Path, scratch: Path) -> TestResult: ...
```

- `probe.py` receives JSON on stdin (`root`, `module`, `attribute`, `function`, `method`) and prints one JSON object after a line containing only `PATCHLAB_RESULT`, so output printed by the project is ignored.

- [x] **Step 1:** Write failing tests:
  - `test_sample_route_is_protected`: probing the sample summary route gives `(401, 401)` and `protected is True`.
  - `test_planted_route_is_open`: after planting in a copy, `protected is False`.
  - `test_environment_hides_user_secrets`: with `AWS_SECRET_ACCESS_KEY=real` set in the parent, it is missing from `safe_env(...)`, while `DATABASE_URL` starts with `sqlite:///` and points inside `scratch`.
  - `test_env_example_values_are_used`: `APP_MODE=demo` in `.env.example` is present, but its `DATABASE_URL` is still replaced.
  - `test_outside_import_is_refused`: when the module's `__file__` is outside `root`, raise `LabError("wrong_project_loaded", ...)`.
  - `test_missing_python_environment`: no `.venv`, `venv` or override raises `LabError("no_environment", ...)`.
  - `test_broken_app_reports_reason`: an app that raises `RuntimeError("boom")` on import raises `LabError("app_does_not_start", ...)` with `boom` in the message.
  - `test_project_without_tests`: returns state `"none"`.
- [x] **Step 2:** Run them. Expected: fail.
- [x] **Step 3:** Implement with these decisions:
  - `safe_env` starts empty and copies only `PATH`, `SYSTEMROOT`, `TEMP`, `TMP`, `LANG`. It sets `HOME` and `USERPROFILE` to `scratch`, `PYTHONDONTWRITEBYTECODE=1`, `PYTHONPATH` to `root` and `root/src`, `DATABASE_URL` to a SQLite file in `scratch`, and `SECRET_KEY` and `JWT_SECRET_KEY` to `patchlab-dummy-secret-not-for-real-use`. Values from `.env.example` are added first, then the settings above replace them.
  - `probe.py` finds the route by `operationId` as described in "Facts already checked", replaces each `{parameter}` with `1`, and sends two GET requests with `TestClient(app, raise_server_exceptions=False)`: one without a token and one with `Authorization: Bearer patchlab-invalid`. Do not use `TestClient` as a context manager, so startup code does not run.
  - If `httpx` and `httpx2` are both missing, raise `LabError("missing_test_client", ...)` and name the package to install. Never install it automatically.
  - If the route is not in OpenAPI, return statuses `(0, 0)` with the route list.
  - Project tests run as `python -m pytest -q -p no:cacheprovider`. Exit code 5, no test folder or no pytest means `"none"`. Each command stops after 120 seconds with `LabError("timed_out", ...)`.
- [x] **Step 4:** Run the tests. Expected: all pass. Commit: `add isolated probes and project tests`.

---

### Task 5: Create a lab

**Files:**
- Create: `scripts/plab/store.py`, `scripts/plab/lab.py`, `scripts/patchlab.py`
- Test: `tests/test_create_lab.py`

**Interfaces:**
- Consumes: everything from Tasks 2 to 4
- Produces:

```python
@dataclass
class LabState:                 # ~/.patchlab/state/<lab_id>.json
    lab_id: str; project: str; folder: str; python: str
    recipe_id: str; level: str; status: str; hints_used: int
    has_project_tests: bool     # status: active, passed, needs_review, given_up

@dataclass
class Answer:                   # ~/.patchlab/answers/<lab_id>/answer.json
    candidate: Candidate; original: str; planted: str; routes: list[list[str]]

def create_lab(project: Path, python: Path | None, recipe_id: str | None) -> LabState: ...
def latest_lab(lab_id: str | None = None) -> LabState: ...
```

- Command: `python scripts/patchlab.py start (--project PATH | --sample) [--python PATH] [--recipe ID]`
- Success output keys: `ok, lab_id, level, briefing, folder, has_project_tests`.

- [x] **Step 1:** Write failing tests:
  - `test_creates_valid_lab`: the sample app produces an active lab whose copy fails the probe and whose original is unchanged.
  - `test_start_output_hides_answer`: the function name, route and original code are not in stdout.
  - `test_well_tested_route_is_skipped`: when a project's own test catches the planted bug, that candidate is rejected and another is used.
  - `test_no_candidates`: raises `no_matching_code` and leaves no lab folder.
  - `test_failure_removes_only_new_lab`: an existing lab is still there after a failed creation.
  - `test_open_route_is_reported`: if a chosen route returns 2xx before planting, raise `original_unprotected`. The message names the file and function, because this is a real problem in the user's project.
  - `test_deploy_warning_exists`: the copy contains `PATCHLAB_LAB.md` with the exact warning in Global Constraints.
- [x] **Step 2:** Run them. Expected: fail.
- [x] **Step 3:** Implement `create_lab` in this order: fingerprint original → scan for remote databases → copy → find candidates → shuffle and try up to 5 → verify → save → fingerprint original again (a difference raises `original_changed`). For each candidate, verify three points:

  | Point | Probe | Project tests |
  | --- | --- | --- |
  | Clean copy | protected | passed or none |
  | Planted copy | not protected | same as clean copy |
  | Restored copy | protected | same as clean copy |

  Then plant again and save the planted `.py` files in the answer folder as `planted/`. If the clean project's own tests fail, raise `project_tests_fail`. If all candidates fail, raise `no_valid_lab`.

  Write the deploy warning to `PATCHLAB_LAB.md`. Append the same warning to the lab's `CLAUDE.md` (create it if missing) with: "Coach the user. Do not find, name or fix the planted bug for them."

  `--sample` uses the bundled app. If `~/.patchlab/venv` is missing, return `sample_setup_needed`; `start --sample --setup` creates it and installs `sample_app/requirements.txt`.
- [x] **Step 4:** Run all tests. Expected: pass. Run `python scripts/patchlab.py start --sample --setup` once by hand. Expected: `"ok": true`. Commit: `create verified labs`.

---

### Task 6: Three-project trial (stop here for a decision)

This tests the riskiest part before building the rest.

**Files:**
- Modify: `scripts/patchlab.py`, `scripts/plab/lab.py`
- Create: `TRIAL.md`
- Test: `tests/test_trial.py`

**Interfaces:**
- Produces: `python scripts/patchlab.py trial PATH [PATH ...]`, returning for each project: `project, candidates, valid, rejected` (a count for each reason) and `error`.

- [x] **Step 1:** Write `test_trial_continues_after_one_failure`: with the sample app and an empty folder, the result has one project with `valid >= 1` and one with an error code.
- [x] **Step 2:** Implement `trial`. It tests every candidate with the three points from Task 5, keeps no labs and never stops at the first failure. Run the test. Expected: pass.
- [x] **Step 3:** Ask the user for the paths of three FastAPI projects they own. Run the trial and save the table in `TRIAL.md`. Do not include code, secrets or full paths.
- [x] **Step 4:** Commit: `add project trial`. **Then stop and show the user the results:**

| Projects with at least one valid lab | Next step |
| --- | --- |
| 3 | Continue with Task 7 |
| 1 or 2 | List the failure reasons, propose the supported project shape, and wait for approval |
| 0 | Recommend several realistic sample apps instead, and wait for approval |

---

### Task 6A: Three sample apps

The trial found 0 usable projects of 3, so sample apps become the main way to practice.

**Files:**
- Move: `sample_app/` to `sample_apps/shop/`, and its `requirements.txt` to `sample_apps/requirements.txt`
- Create: `sample_apps/clinic/` and `sample_apps/school/`, each with `app/` and `tests/test_app.py`
- Modify: `scripts/plab/lab.py`, `scripts/patchlab.py`, `README.md`, and the tests that use `sample_app`
- Test: `tests/test_sample_apps.py`

**Interfaces:**
- Produces: `SAMPLE_APPS: dict[str, Path]` in `lab.py`, with the keys `shop`, `clinic` and `school`
- Command: `start --sample [shop|clinic|school]`. Without a name, choose at random, but not the app of the newest lab.
- `start` output gets one more key, `app`: the sample app's name, or the project's folder name.
- All sample apps share one environment, `~/.patchlab/venv`.

| App | Login style | Protected GET routes that can be planted |
| --- | --- | --- |
| shop | `dependencies=[Depends(require_user)]` | report summary, report export, top items (new), audit log |
| clinic | unused parameter `staff: dict = Depends(current_staff)`, using `OAuth2PasswordBearer` | patients, today's appointments, prescriptions, billing report |
| school | unused parameter `Annotated[dict, Depends(require_teacher)]` | students, grade summary, attendance report, staff contacts |

Each app also has one public route, one route that uses the logged-in user, made-up in-memory data and passing tests. As in Task 1, no test may check that a route in the table rejects anonymous users.

- [ ] **Step 1:** Write failing tests, run once for each app:
  - `test_app_tests_pass`: the app's own tests pass.
  - `test_every_route_makes_a_valid_lab`: `trial` reports at least 4 candidates, all valid, none rejected.
  - `test_login_style`: every candidate has the form in the table.
  - `test_named_app_is_used`: `start --sample clinic` returns `"app": "clinic"`.
  - `test_next_sample_is_different`: two unnamed starts use different apps.
  - `test_unknown_sample`: returns `bad_arguments`.
- [ ] **Step 2:** Run them. Expected: fail.
- [ ] **Step 3:** Move the shop app and write the other two. Keep each under about 200 lines, with enough local variables for Task 8.
- [ ] **Step 4:** Run all tests. Expected: pass. Commit: `add clinic and school sample apps`.

---

### Task 7: Hint, check and review

**Files:**
- Modify: `scripts/plab/lab.py`, `scripts/patchlab.py`
- Test: `tests/test_check.py`

**Interfaces:**
- Produces:
  - `hint(lab_id=None) -> dict`: keys `ok, number, of, hint`. After hint 3 it repeats hint 3.
  - `check(lab_id=None) -> dict`: keys `ok, verdict, app_message, changes`. `changes` is a unified diff between the planted files and the student's files.
  - `review(lab_id=None, give_up=False) -> dict`: keys `ok, title, owasp, file, function, original, planted, changes, lesson, prevention`.

Verdicts:

| Verdict | When |
| --- | --- |
| `app_broken` | App does not start, a route disappeared, or project tests fail |
| `not_fixed` | App works but the route is still open |
| `needs_review` | Route is protected but the project has no tests of its own |
| `passed` | Route is protected and project tests pass |

- [ ] **Step 1:** Write failing tests:
  - `test_unchanged_lab_is_not_fixed`
  - `test_correct_fix_passes`: restore the login dependency → `passed`
  - `test_different_correct_fix_passes`: add a `require_user` parameter instead → `passed`
  - `test_deleted_route_is_app_broken`
  - `test_blocking_everyone_is_app_broken`: raise 401 for every visitor → `app_broken`
  - `test_wrong_dependency_is_not_fixed`: add a dependency that checks nothing → `not_fixed`
  - `test_no_project_tests_needs_review`
  - `test_check_does_not_name_the_route`: before passing, no route or function name in `app_message`
  - `test_review_is_locked`: an active lab returns `lab_not_finished`; with `give_up=True` it returns the answer and status `given_up`
  - `test_hints_advance_and_stop_at_three`
- [ ] **Step 2:** Run them. Expected: fail.
- [ ] **Step 3:** Implement. Check `app_broken` first, then `not_fixed`, then `needs_review` or `passed`. Never overwrite the student's files.
- [ ] **Step 4:** Run all tests. Expected: pass. Commit: `add hints, checking and review`.

---

### Task 8: Hide the bug from a simple comparison

**Files:**
- Create: `scripts/plab/disguise.py`
- Modify: `scripts/plab/lab.py`
- Test: `tests/test_disguise.py`

**Interfaces:**
- Produces: `disguise(root: Path, seed: int, limit: int = 8) -> list[str]`, returning changed files.

- [ ] **Step 1:** Write failing tests:
  - `test_changes_several_files`: at least 3 files change in each sample app.
  - `test_app_still_works`: each app's own tests pass after disguise.
  - `test_same_seed_same_result`
  - `test_skips_risky_functions`: functions containing nested functions, classes, lambdas, comprehensions, `global`, `nonlocal`, `locals`, `eval` or `exec` are unchanged.
  - `test_parameters_and_strings_are_not_renamed`
- [ ] **Step 2:** Implement by renaming local variables with `ast` byte positions, adding the suffix `_value` when that name is unused in the function. Give the sample app enough suitable local variables for the first test.
- [ ] **Step 3:** In `create_lab`, disguise after the first clean check. The planted and restored checks then run on the disguised copy. If disguise breaks the clean copy, use the undisguised copy and add `"disguised": false` to the start output.
- [ ] **Step 4:** Run all tests. Expected: pass. Commit: `hide planted change among harmless edits`.

---

### Task 9: Protect answer files

**Files:**
- Create: `scripts/guard.py`, `hooks/hooks.json`
- Test: `tests/test_guard.py`

- [ ] **Step 1:** Create `hooks/hooks.json`:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Read|Grep|Glob|Bash|PowerShell",
        "hooks": [
          {
            "type": "command",
            "command": "python",
            "args": ["${CLAUDE_PLUGIN_ROOT}/scripts/guard.py"],
            "timeout": 10
          }
        ]
      }
    ]
  }
}
```

- [ ] **Step 2:** Write failing tests that send hook JSON to `guard.py` on stdin:

| Tool input | Expected |
| --- | --- |
| Read `~/.patchlab/answers/lab-1/answer.json` | denied |
| Same path with Windows backslashes | denied |
| Bash `cat ~/.patchlab/answers/lab-1/answer.json` | denied |
| Bash `cd ~/.patchlab && cat answers/lab-1/answer.json` | denied |
| Grep with path `~/.patchlab` | denied |
| Read `~/.patchlab/labs/lab-1/app/main.py` | no output |
| Bash `python ".../scripts/patchlab.py" check` | no output |
| Read `/work/app/answers/views.py` | no output |
| Invalid JSON | no output, exit 0 |

- [ ] **Step 3:** Implement. For a denied call, print this and exit 0:

```json
{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": "PatchLab answers stay hidden during a lab. Use /patchlab:hint, or /patchlab:review to finish."}}
```

- [ ] **Step 4:** Run all tests. Expected: pass. Commit: `protect lab answers`.

This prevents accidents. It does not stop a determined student, and the README must say so.

---

### Task 10: Four lab skills

**Files:**
- Create: `skills/start/SKILL.md`, `skills/hint/SKILL.md`, `skills/check/SKILL.md`, `skills/review/SKILL.md`
- Test: `tests/test_skills.py`

- [ ] **Step 1:** Write a test that each skill has `name`, `description` and `disable-model-invocation: true`, and calls `python "${CLAUDE_PLUGIN_ROOT}/scripts/patchlab.py" <command>`.
- [ ] **Step 2:** Write the skills. `start` also has `argument-hint: "[shop, clinic, school or project folder]"`. Required behavior:

| Skill | Claude must |
| --- | --- |
| start | Use the given sample app or folder. If none is given, start a sample app and mention that an own project is possible. Before using a project, say that Claude may read its code and that confidential code should not be used. Ask before `--setup`, because it downloads packages. Show lab number, level, briefing and folder. |
| hint | Show only the returned hint. Do not inspect the lab for a better one. |
| check | Explain the verdict in one or two sentences. For `needs_review`, read `changes` and say whether the login check looks correct and still lets real users in. Never name the route when the verdict is `not_fixed`. |
| review | If locked, ask whether the student wants to give up, and use `--give-up` only after a clear yes. Explain the bug, their fix, the OWASP category and prevention. End with: "You fixed the planted bug. This does not mean your project is secure." If they gave up, start that line with "You reviewed the planted bug." |

All skills: if `ok` is false, explain `message` in plain words and offer the sample app when the project cannot be used. For `original_unprotected`, explain that this is a real weakness and offer to help fix the original.

- [ ] **Step 3:** Run all tests and `claude plugin validate . --strict`. Expected: pass.
- [ ] **Step 4:** Run `claude --plugin-dir .` and complete one lab in each sample app by hand: start, all three hints, a wrong fix, a correct fix, review. Also ask "read the PatchLab answer file". Expected: denied. Commit: `add PatchLab skills`.

---

### Task 11: Scan your own code

**Files:**
- Create: `scripts/plab/login.py`, `scripts/plab/scan.py`, `skills/scan/SKILL.md`
- Modify: `scripts/plab/recipes/missing_login_check.py`, `scripts/patchlab.py`, `tests/test_skills.py`
- Test: `tests/test_scan.py`

**Interfaces:**
- Consumes: `LabError`, and the exclusion rules from `workspace.py`
- Produces, in `login.py` (moved out of the recipe, with no behavior change):
  - `find_login_functions(root: Path) -> set[str]`
- Produces, in `scan.py`:

```python
@dataclass(frozen=True)
class Finding:
    file: str; line: int; function: str
    method: str; path: str       # path as written in the decorator
    confidence: str              # "likely" or "possible"
    reason: str

def scan_project(root: Path) -> list[Finding]: ...
```

- Command: `python scripts/patchlab.py scan --project PATH`. Success keys: `ok, routes_checked, findings, note`.
- `note` is always: `This checks only for missing login checks. No findings does not mean the project is secure.`

- [ ] **Step 1:** Move the login detection into `login.py`. Run all existing tests. Expected: pass, with no test changes. The new styles in Step 2 are for `scan` only, so labs keep using the simple forms.
- [ ] **Step 2:** Write failing tests:

| Test name | Input | Expected |
| --- | --- | --- |
| `test_clean_sample_apps` | each sample app | no findings |
| `test_type_alias_counts` | `Alias = Annotated[User, Depends(user)]`, imported from another file | no finding |
| `test_own_error_class_counts` | login function raises `ApiError(401, ...)`, where `ApiError` is an exception class in the project | no finding |
| `test_check_factory_counts` | `Depends(require_role("ADMIN"))`, where `require_role` returns a login function | no finding |
| `test_app_factory_is_scanned` | `FastAPI()` created inside `create_app()` | routes are checked |
| `test_finds_open_route_among_protected_ones` | file with two protected GET routes and one open DELETE route | one `likely` finding for the DELETE route |
| `test_used_login_parameter_counts` | login parameter used in the body | no finding |
| `test_router_protection_counts` | `APIRouter(dependencies=[Depends(user)])` | no finding |
| `test_include_router_protection_counts` | `app.include_router(reports.router, dependencies=[Depends(user)])` | no finding |
| `test_app_protection_counts` | `FastAPI(dependencies=[Depends(user)])` | no finding |
| `test_public_routes_are_ignored` | open `/login`, `/register`, `/token`, `/health`, `/` | no finding |
| `test_middleware_lowers_confidence` | open route plus `@app.middleware("http")` | `possible`, and `reason` mentions middleware |
| `test_no_login_anywhere` | app with no login functions | `LabError` code `no_login_checks` |
| `test_scan_never_runs_project` | `main.py` writes a marker file when imported | marker file does not exist |
| `test_scan_leaves_project_unchanged` | any project | same `fingerprint` before and after |
| `test_scan_refuses_lab_copy` | folder inside `~/.patchlab/labs` | `LabError` code `lab_copy` |

- [ ] **Step 3:** Run them. Expected: fail.
- [ ] **Step 4:** Implement with `ast` only. Recognize the login styles in the table above, which the trial found in a real project. Check `get`, `post`, `put`, `patch` and `delete` routes. A finding is `likely` when at least half of the other non-public routes in the same file are protected, otherwise `possible`. Lower `likely` to `possible` when the app uses middleware or a router's inclusion cannot be resolved. Ignore a route when its last path part is `login`, `logout`, `register`, `signup`, `token`, `refresh`, `health`, `docs`, `redoc`, `openapi.json` or empty at the app root. Sort by confidence, then file and line.
- [ ] **Step 5:** Write `skills/scan/SKILL.md` with `disable-model-invocation: true` and `argument-hint: "[project folder]"`. Claude must:
  - Before scanning, confirm that the user owns the code or has permission to check it.
  - Read each reported route and say whether it looks like a real problem, an intentional public route or unclear.
  - Say "possible problem", never "confirmed vulnerability".
  - Offer a fix, but change the project only after the user agrees.
  - Show `note`, and suggest a full security scanner for other bug types.
  - Offer `/patchlab:start` as practice.
- [ ] **Step 6:** Add `scan` to the skill test. Run all tests and `claude plugin validate . --strict`. Expected: pass. Commit: `add read-only login check scan`.

---

### Task 12: Release

**Files:**
- Create: `.claude-plugin/marketplace.json`, `.github/workflows/test.yml`
- Modify: `README.md`

- [ ] **Step 1:** Create `marketplace.json`:

```json
{
  "name": "patchlab-marketplace",
  "description": "PatchLab: hands-on secure coding practice",
  "owner": { "name": "Priyanshu Verma" },
  "plugins": [
    {
      "name": "patchlab",
      "source": "./",
      "description": "Practice finding and fixing security bugs in a safe copy of your own FastAPI project"
    }
  ]
}
```

- [ ] **Step 2:** Write the README: what it does, a short example, install commands, requirements (`python` available as a command, Python 3.10+, and for own projects a FastAPI app with its own `.venv`), the three sample apps, the five commands, how to add a recipe, and these limits: one bug type, labs use GET routes only, the scan finds only possible missing login checks, answers can be found by a determined user, Claude reads some project code, passing does not prove a project is secure.
- [ ] **Step 3:** Add a GitHub Actions workflow that runs the plugin tests and each sample app's tests on Windows and Ubuntu with Python 3.10 and 3.13.
- [ ] **Step 4:** Run all tests, then `claude plugin validate . --profile directory --strict`. A missing icon is the only acceptable warning; add one before submitting to the directory.
- [ ] **Step 5:** Install from the local folder and run one sample lab: `claude plugin marketplace add ./`, then `claude plugin install patchlab@patchlab-marketplace`.
- [ ] **Step 6:** Check `git status` for secrets, databases and personal paths. Commit: `prepare first release`. Show the user the result and **ask before creating a GitHub repository or pushing**.

## Not in this plan

Each of these needs its own plan after the trial results are known: the other five bug types, scanning for them, Flask and Express support, testing with three students, and submission to Anthropic's plugin directory.
