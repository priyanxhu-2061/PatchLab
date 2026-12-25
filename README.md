# PatchLab

PatchLab is a Claude Code plugin for practicing secure coding. It copies a FastAPI project, plants
one realistic security bug in the copy, and coaches you to find it, fix it and prove the fix with
tests. Your original project is never edited.

Security scanners find problems for you. PatchLab trains you to find them yourself. It is for
developers who want to spot security mistakes in code review, and for students who need realistic
defensive practice.

> **Status: in development (0.1.0, not released).** Creating a lab works from the command line. The
> `/patchlab:*` commands do not exist yet, so the plugin cannot be used from inside Claude Code.

| Part | Status |
| --- | --- |
| Safe project copy, bug planting, lab verification | Works |
| Sample app | Works |
| `start` and `trial` on the command line | Work |
| Hints, fix checking and review | Planned |
| Harmless edits that hide the bug from a file comparison | Planned |
| Hook that keeps Claude away from the answer files | Planned |
| `/patchlab:*` commands and marketplace install | Planned |
| Read-only scan of your own code | Planned |

## Try it

You need Python 3.10 or newer, available as `python`.

```bash
git clone https://github.com/priyanxhu-2061/PatchLab.git
cd PatchLab
python scripts/patchlab.py start --sample --setup
```

`--setup` downloads FastAPI, httpx and pytest into `~/.patchlab/venv`. You need it only once.
The command prints one JSON object, shown here on several lines:

```json
{
  "ok": true,
  "lab_id": "lab-1",
  "level": "easy",
  "briefing": "A tester says they could read private information without logging in.",
  "folder": "/home/you/.patchlab/labs/lab-1",
  "has_project_tests": true
}
```

Open the folder, find the route that lost its login check and fix it. Until `check` is built,
PatchLab cannot grade your fix. The answer is in `~/.patchlab/answers/lab-1/answer.json`.

## Use your own project

```bash
python scripts/patchlab.py start --project path/to/project
```

The project needs:

- a FastAPI app created outside any function, such as `app = FastAPI()`
- its own `.venv` or `venv` folder with its requirements and `httpx`, or a path given with `--python`
- a GET route with a login check in one of these forms:

```python
@router.get("/reports", dependencies=[Depends(require_user)])

def reports(user: User = Depends(require_user)):             # user is not used in the function

def reports(user: Annotated[User, Depends(require_user)]):   # user is not used in the function
```

PatchLab recognizes a login check when the function does one of these things:

- creates an `HTTPException` with status 401 or 403
- depends on a `fastapi.security` object, such as `OAuth2PasswordBearer`
- depends on another login check

**Many real projects do not fit yet.** In the [first trial](TRIAL.md), none of three projects could
be used for a lab. One had no login, one used an unsupported style, and one had an unfinished login
check. The sample app always fits.

## Commands

| Command | What it does |
| --- | --- |
| `start --sample [--setup]` | Creates a lab from the bundled sample app |
| `start --project PATH` | Creates a lab from your own project |
| `trial PATH [PATH ...]` | Tests every matching route in each project and keeps no lab |

| Option | For | Meaning |
| --- | --- | --- |
| `--python PATH` | `start`, `trial` | The Python to run the project with, if it is not in `.venv` or `venv` |
| `--recipe ID` | `start` | The bug to plant. The only one so far is `missing-login-check` |

Run them as `python scripts/patchlab.py <command>`. Success prints `"ok": true` and exits with 0.
Failure prints `"ok": false` with a `code` and a `message`, and exits with 1.

These Claude Code commands are planned:

| Command | What it will do |
| --- | --- |
| `/patchlab:start` | Create a lab and show the briefing |
| `/patchlab:hint` | Give one hint at a time: the area, then the file, then the idea |
| `/patchlab:check` | Say whether the hole is closed and the app still works |
| `/patchlab:review` | Explain the bug, your fix and how to prevent it |
| `/patchlab:scan` | List routes in your own code that may be missing a login check, without running it |

## How a lab is made

1. PatchLab takes a fingerprint of your project and looks for remote database addresses.
2. It copies the project to `~/.patchlab/labs/`.
3. It finds matching routes, shuffles them and tries up to five.
4. For each route, it checks the copy at three points:

| Copy | Route without a valid login | Project's own tests |
| --- | --- | --- |
| Clean | Refused with 401 or 403 | Pass, or there are none |
| With the bug | Open | Same result as the clean copy |
| Restored | Refused again | Same result as the clean copy |

5. It plants the bug again in the first route that passes, and saves the answer in a separate folder.
6. It takes the fingerprint again. If your project changed, it deletes the lab and tells you.

The script plants the bug from a fixed recipe. Claude does not choose it or see it in the output.

## Bugs

| Level | Bug | What you learn | Status |
| --- | --- | --- | --- |
| Easy | A login check is missing on one route (OWASP A07:2025, CWE-306) | Authentication on every route | Works |
| Easy | Error messages reveal internal details | Safe error handling | Planned |
| Medium | A user can open another user's record | Ownership checks | Planned |
| Medium | A database query is built from raw text | Parameterized queries | Planned |
| Hard | A user can set a field such as `role` | Allowlisting input fields | Planned |
| Hard | An expired login token is still accepted | Token validation | Planned |

## Safety

- **Your project:** PatchLab works only in the copy, and compares fingerprints before and after. The
  fingerprint covers the same files as the copy.
- **Secrets:** the copy leaves out `.env` files, keys, databases, logs, git history, installed
  packages, links and files over 5 MB. It keeps `.env.example`.
- **Environment:** project code runs with dummy secrets, a temporary SQLite `DATABASE_URL` and none
  of your other environment variables, apart from basic ones such as `PATH`.
- **Requests:** PatchLab calls routes through FastAPI's in-process test client, not over the network.
- **Labs:** every lab contains the notice "This lab contains a deliberate bug. Do not deploy it."

PatchLab is not a sandbox. It runs the project's code and tests on your computer, with your file and
network access, so use only projects you trust.

## Limits

- There is one bug type, for GET routes in FastAPI projects.
- PatchLab refuses a project that contains a full remote database address, such as
  `postgresql://user@db.example.com/app`. It does not notice a host stored on its own, such as
  `DB_HOST = "db.example.com"`. Do not use a project whose code or tests can reach a live database.
- These styles are not recognized yet: login checks behind a type alias
  (`CurrentUser = Annotated[User, Depends(...)]`), custom error classes, apps made by a factory
  function, and custom operation IDs.
- The answer is an ordinary file on your computer, so a determined student can open it.
- When you use Claude in a lab, it may read the project's code. Do not use confidential projects.
- Fixing the planted bug does not prove that your real project is secure.
- The tests have been run on Linux only. The code is written for Windows and macOS too.

## When something goes wrong

| Code | Meaning | What to do |
| --- | --- | --- |
| `sample_setup_needed` | The sample app has no environment yet | Add `--setup` |
| `no_environment` | No Python environment was found | Create `.venv` in the project, or use `--python` |
| `missing_test_client` | FastAPI's test client needs `httpx` | Install `httpx` in the project's environment |
| `app_not_found` | There is no `app = FastAPI()` line | Use the sample app |
| `app_does_not_start` | The app fails when it is imported | Read the reason in the message |
| `wrong_project_loaded` | Python loaded your original project, often after `pip install -e` | Use an environment without that install |
| `remote_database` | The code contains a remote database address | Move the address to `.env` |
| `project_tests_fail` | The project's tests fail before planting | Fix the tests first |
| `no_matching_code` | No route has a login check in a supported form | Use the sample app |
| `no_valid_lab` | Matching routes were found, but none made a fair lab | Use the sample app |
| `original_unprotected` | **A real problem:** a route in your project seems to need a login but is open | Check the route named in the message |
| `original_changed` | Your project changed while the lab was being made | Do not edit during `start`, and check for tests that write outside the project copy |
| `timed_out` | The project took longer than 120 seconds | Use a smaller project or the sample app |

## Files

Labs are stored in `~/.patchlab/`. Set `PATCHLAB_HOME` to use another folder.

```text
~/.patchlab/
├── labs/lab-1/       the copy you work in
├── answers/lab-1/    the answer and the planted files
├── state/lab-1.json  lab status
└── venv/             environment for the sample app
```

The code uses only the Python standard library, except `probe.py`, which runs with the target
project's Python.

```text
scripts/patchlab.py         command line
scripts/probe.py            calls one route inside the target project's Python
scripts/plab/workspace.py   copy, fingerprint and database address check
scripts/plab/runner.py      safe environment, route checks and project tests
scripts/plab/lab.py         lab creation and trial
scripts/plab/store.py       lab state and answers
scripts/plab/recipes/       one file per bug
sample_apps/                shop, clinic and school, each with its own tests
tests/                      PatchLab's tests
```

## Development

```bash
python -m venv .venv
.venv/bin/python -m pip install -r sample_apps/requirements.txt pytest-xdist
.venv/bin/python -m pytest -n auto
```

On Windows, use `.venv\Scripts\python` instead of `.venv/bin/python`.

To add a bug, create a class in `scripts/plab/recipes/` that follows `Recipe` in `base.py`, and add
it to `RECIPES` in `recipes/__init__.py`. A recipe has:

- `find`, which lists the places where the bug fits
- `plant`, which returns the changed source and leaves every other byte alone
- the level, OWASP category, briefing, three hints, lesson and prevention

Lab verification currently tests for a missing login, so other kinds of bugs also need their own
check in `lab.py`.

More detail: [design](DESIGN.md), [implementation plan](PLAN.md), [trial results](TRIAL.md).

## License

[MIT](LICENSE)
