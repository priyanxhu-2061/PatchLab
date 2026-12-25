# PatchLab

<img src=".claude-plugin/icon.png" alt="PatchLab icon: a bug with a plaster on its back" width="128">

PatchLab is a Claude Code plugin for practicing secure coding. It copies a small FastAPI app, plants
one realistic security bug in the copy, and coaches you to find it, fix it and prove the fix with
tests. You can practice on three bundled sample apps or on your own project, which is never edited.

Security scanners find problems for you. PatchLab trains you to find them yourself. It is for
developers who want to spot security mistakes in code review, and for students who need realistic
defensive practice.

## Install

You need Claude Code and Python 3.10 or newer, available as the command `python`. If you have only
`python3`, which is common on a Mac, create and activate a virtual environment, then start `claude` from
the same terminal. In Claude Code:

```text
/plugin marketplace add priyanxhu-2061/PatchLab
/plugin install patchlab@patchlab-marketplace
```

## A lab from start to finish

```text
> /patchlab:start clinic

Lab 1 · Easy · clinic
Report: "A tester says they could read private information without logging in."
Your job: find the cause and fix it without breaking the app.
Folder: /home/you/.patchlab/labs/lab-1

> /patchlab:hint        Look at how the app decides who may call each route...

  (you edit the code in the lab folder)

> /patchlab:check       Passed: the hole is closed, and the app's own tests still pass.
> /patchlab:review      The bug, your fix, its OWASP category and how to prevent it
```

The first lab with a sample app asks before it downloads FastAPI, httpx and pytest into
`~/.patchlab/venv`.

## Commands

| Command | What it does |
| --- | --- |
| `/patchlab:start [shop, clinic, school or folder] [easy, medium or hard]` | Creates a lab and shows the briefing. Without a name, it picks a sample app. Without a level, the lab is easy |
| `/patchlab:hint` | Gives one hint at a time: the area, then the file, then the idea |
| `/patchlab:check` | Says whether the hole is closed and the app still works |
| `/patchlab:review` | Explains the bug, your fix and how to prevent it. Before you pass, it asks whether you want to give up |
| `/patchlab:scan [folder]` | Lists routes in your own code that may be missing a login check |

`check` gives one of four verdicts:

| Verdict | Meaning |
| --- | --- |
| `passed` | The hole is closed and the app's own tests pass |
| `needs_review` | The hole is closed, but the project has no tests to prove that the app still works |
| `not_fixed` | The app works, but the hole is still open |
| `app_broken` | The app does not start, a route is gone, its tests fail, or a user can no longer open their own record |

## Bugs

| Level | Bug | What a tester reports | Works in |
| --- | --- | --- | --- |
| Easy | A login check is missing (A07:2025, CWE-306) | Someone read private information without logging in | Sample apps and your own project |
| Easy | An error message reveals internal details (A10:2025, CWE-209) | An error message told them how the app works inside | Sample apps |
| Medium | An owner check is missing (A01:2025, CWE-639) | A user opened a record that belongs to someone else | Sample apps |
| Medium | A database query is built from raw text (A05:2025, CWE-89) | Odd punctuation in a search returned a record that does not match | Sample apps |
| Hard | A user can set protected fields such as `role` (A08:2025, CWE-915) | A user's page shows a value that only staff should set | Sample apps |
| Hard | An expired login is still accepted (A07:2025, CWE-613) | An old device still opens an account after its login should have ended | Sample apps |

To choose a level, run `/patchlab:start shop medium`. Each level has two bugs, and PatchLab chooses one.
Most bugs work only in the sample apps, because PatchLab must know their users and records, and how to
make a route fail. Labs in your own project always use the missing login check.

## Sample apps

| App | How it checks logins |
| --- | --- |
| `shop` | `dependencies=[Depends(...)]` in the route decorator |
| `clinic` | A parameter with `Depends(...)` and `OAuth2PasswordBearer` |
| `school` | A parameter with `Annotated[..., Depends(...)]` |

Each app has four places for the missing login check and three for each other bug, so there are 57
different labs. The search routes use a small SQLite database that exists only in memory.

## Use your own project

```text
/patchlab:start path/to/project
```

The project needs:

- a FastAPI app created outside any function, such as `app = FastAPI()`
- its own `.venv` or `venv` folder with its requirements and `httpx`
- a GET route with a login check in one of these forms:

```python
@router.get("/reports", dependencies=[Depends(require_user)])

def reports(user: User = Depends(require_user)):             # user is not used in the function

def reports(user: Annotated[User, Depends(require_user)]):   # user is not used in the function
```

The login check itself must create an `HTTPException` with status 401 or 403, or depend on a
`fastapi.security` object or on another login check.

**Many real projects do not fit.** In a [trial](TRIAL.md), none of three did. The sample apps always
fit.

## Scan your own code

`/patchlab:scan` reads a project and lists GET, POST, PUT, PATCH and DELETE routes without a login
check. It never runs or changes the project. It understands more styles than the labs do, such as
type aliases, custom error classes, role checks and apps made by a function.

- `likely` means that at least half of the other private routes in the same file are protected.
- `possible` means that PatchLab is less sure, for example because the app has its own middleware.

Routes such as `/login` and `/health` are ignored. A route that answers 401 or 403 in its own code
counts as protected. The scan can miss problems and can report routes that are public on purpose.
Scan only code that you own or have permission to check.

## How a lab is made

1. PatchLab takes a fingerprint of your project and looks for remote database addresses.
2. It copies the project to `~/.patchlab/labs/`.
3. It finds matching routes, shuffles them and tries up to five.
4. It renames some local variables, so that comparing files does not point straight at the bug.
5. For each route, it checks the copy at three points:

| Copy | Private information | Project's own tests |
| --- | --- | --- |
| Clean | Protected | Pass, or there are none |
| With the bug | Open | Same result as the clean copy |
| Restored | Protected again | Same result as the clean copy |

   How PatchLab tests this depends on the bug:

   - Missing login check: it asks without a valid login.
   - Missing owner check: it asks as a different user. It also checks that the owner can still open
     the record.
   - Raw SQL: it searches for two texts that try to change the query. It also checks that ordinary
     names still work, including one with an apostrophe.
   - Leaking error: it makes the route fail, and looks for words in the answer that must stay inside
     the app, such as a table name. It keeps only whether it found one, not the text of the answer.
   - Protected fields: it saves an ordinary change, then sends fields that only staff should set, and
     reads the page again after each. The changes exist only in memory and are gone after the check.
   - Expired login: it signs in with a good login, a forged one and one that ended ten minutes ago.
     It signs these with the sample app's demo key, and never uses a key from your own project.

6. It plants the bug again in the first route that passes, and saves the answer in a separate folder.
7. It takes the fingerprint again. If your project changed, it deletes the lab and tells you.

The script plants the bug from a fixed recipe. Claude does not choose it or see it in
the output, and a hook stops Claude from opening the answer files.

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

- There are six bug types, for FastAPI projects only. The bugs are in GET routes, PATCH routes and
  login functions.
- PatchLab refuses a project that contains a full remote database address, such as
  `postgresql://user@db.example.com/app`. It does not notice a host stored on its own, such as
  `DB_HOST = "db.example.com"`. Do not use a project whose code or tests can reach a live database.
- Labs do not support login checks behind a type alias
  (`CurrentUser = Annotated[User, Depends(...)]`), custom error classes, apps made by a function, or
  custom operation IDs.
- A determined student can find the answer. It is an ordinary file on your computer, the hook only
  prevents accidents, and the original sample apps are public.
- For a missing login check, `check` relies on the project's own tests to notice a fix that
  locks out real users.
  If your project does not test the route with a logged-in user, `passed` can be wrong.
- In medium labs, `check` looks at status codes. A fix that answers a refused request with 200 and an
  empty result counts as not fixed.
- In leaking error labs, `check` looks for a fixed list of words. A message that describes the inside
  of the app in other words would pass.
- In protected field labs, a fix that lists the forbidden fields passes if the list is complete.
  `review` explains why a list of allowed fields is safer.
- In expired login labs, a fix that mixes local time and UTC passes on a computer that is set to UTC,
  because the two are the same there.
- In raw SQL labs, `check` tries two attacks. A filter written to stop exactly these two would pass.
- `/patchlab:scan` looks only for missing login checks, not for the other bugs.
- When you use Claude in a lab, it may read the project's code. Do not use confidential projects.
- Fixing the planted bug does not prove that your real project is secure.
- PatchLab is tested on Linux and Windows. It is written for macOS too, but not tested there.

## When something goes wrong

| Code | Meaning | What to do |
| --- | --- | --- |
| `sample_setup_needed` | The sample apps have no environment yet | Agree to the setup, or add `--setup` |
| `no_environment` | No Python environment was found | Create `.venv` in the project, or use `--python` |
| `missing_test_client` | FastAPI's test client needs `httpx` | Install `httpx` in the project's environment |
| `app_not_found` | There is no `app = FastAPI()` line | Use a sample app |
| `app_does_not_start` | The app fails when it is imported | Read the reason in the message |
| `wrong_project_loaded` | Python loaded your original project, often after `pip install -e` | Use an environment without that install |
| `remote_database` | The code contains a remote database address | Move the address to `.env` |
| `project_tests_fail` | The project's tests fail before planting | Fix the tests first |
| `no_matching_code` | No route has a security check in a supported form | Use a sample app |
| `no_valid_lab` | Matching routes were found, but none made a fair lab | Use a sample app |
| `level_needs_sample` | This bug works only in the sample apps | Use a sample app, or the level easy without `--recipe` |
| `lab_not_finished` | The lab has no passing check yet | Run `check`, or give up |
| `no_login_checks` | The scan found no login check at all | Check whether the app should have a login |
| `original_unprotected` | **A real problem:** a route in your project seems to need a login but is open | Check the route named in the message |
| `original_changed` | Your project changed while the lab was being made | Do not edit during `start`, and check for tests that write outside the project copy |
| `timed_out` | The project took longer than 120 seconds | Use a smaller project or a sample app |

## Files

Labs are stored in `~/.patchlab/`. Set `PATCHLAB_HOME` to use another folder.

```text
~/.patchlab/
├── labs/lab-1/       the copy you work in
├── answers/lab-1/    the answer and the planted files
├── state/lab-1.json  lab status
└── venv/             environment for the sample apps
```

The code uses only the Python standard library, except `probe.py`, which runs with the target
project's Python.

```text
skills/                     the five commands
hooks/hooks.json            runs the answer guard
scripts/patchlab.py         command line
scripts/guard.py            keeps Claude away from the answer files
scripts/probe.py            calls one route inside the target project's Python
scripts/plab/workspace.py   copy, fingerprint and database address check
scripts/plab/runner.py      safe environment, route checks and project tests
scripts/plab/lab.py         lab creation, hints, grading, review and trial
scripts/plab/disguise.py    harmless edits that hide the bug
scripts/plab/login.py       recognizes login checks
scripts/plab/scan.py        read-only scan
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

On Windows, use `.venv\Scripts\python` instead of `.venv/bin/python`. To try the plugin without
installing it, run `claude --plugin-dir .`.

The commands also work without Claude, and print one JSON object:

```bash
python scripts/patchlab.py start --sample shop --setup
```

| Command | Options |
| --- | --- |
| `start` | `--sample [NAME]` or `--project PATH`; `--setup`, `--python PATH`, `--level easy`, `medium` or `hard`, `--recipe ID` |
| `hint`, `check` | `--lab ID` |
| `review` | `--lab ID`, `--give-up` |
| `scan` | `--project PATH` |
| `trial PATH [PATH ...]` | `--python PATH`. Tests every matching route in each project and keeps no lab |

To add a bug, create a class in `scripts/plab/recipes/` that follows `Recipe` in `base.py`, and add
it to `RECIPES` in `recipes/__init__.py`. A recipe has:

- `find`, which lists the places where the bug fits
- `plant`, which returns the changed source and leaves every other byte alone
- `visits`, which lists the requests that test the route
- `is_safe`, `is_open` and `still_works`, which judge the answers to those requests
- the messages that `check` shows, and the level, OWASP category, briefing, three hints, lesson and
  prevention

A recipe that needs known users or records reads them from a file in
`sample_apps/`, such as `visitors.json`. These files are never copied into a lab.

More detail: [design](DESIGN.md), [first plan](PLAN.md),
[owner check plan](docs/plans/2-record-owner.md), [raw SQL plan](docs/plans/3-raw-sql.md),
[leaking error plan](docs/plans/4-leaking-errors.md),
[protected field plan](docs/plans/5-protected-fields.md),
[expired login plan](docs/plans/6-expired-login.md),
[trial results](TRIAL.md),
[student test](docs/student-test/README.md).

## License

[MIT](LICENSE)
