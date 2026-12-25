# Leaking Error Message Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (recommended) or superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Release PatchLab 0.4.0 with a fourth bug, at easy level: an error message tells visitors about the inside of the app.

**Architecture:** Each sample app gets three routes that work for this year and fail for old years, and that answer the failure with a safe message. A new recipe replaces that message with the text of the caught error. Status codes cannot show this bug, so the probe also reports whether an answer contains words that must stay inside the app.

**Tech Stack:** As in `PLAN.md`. Nothing new to install.

**Spec:** `DESIGN.md`

## Global Constraints

- The Global Constraints in `PLAN.md` still apply, including Windows support and no answer in the output of `start`, `hint` or `check`.
- Version: `0.4.0`.
- Labs with this bug use the sample apps only, because PatchLab cannot make a stranger's app fail on purpose. Easy labs in the user's own project keep using the login bug.
- No route contacts a network address, and no lab or test creates a file outside the lab.
- PatchLab never prints or stores the text of an answer. It keeps only the status code and whether a hidden word was found.
- Labs made with earlier versions must still work with `hint`, `check` and `review`.

## Facts already checked

A throwaway test added two failing routes to a copy of the shop app: one opens a missing file, and one reads a missing database table. It planted the bug after disguise and tried four other handlers. Every row answered 401 without a login and 200 for this year.

| Copy | Status of the failing request | Missing file | Missing table |
| --- | --- | --- | --- |
| Clean | 503 | safe message | safe message |
| Planted: `str(error)` | 503 | shows the server's folder | shows the table name |
| `repr(error)` | 503 | shows `FileNotFoundError(2, ...)` | shows the table name |
| `type(error).__name__` | 503 | shows `FileNotFoundError` | shows `OperationalError` |
| Another safe message | 503 | safe | safe |
| Handler removed | 500 | safe | safe |

- The status is the same for the clean and the planted copy, so PatchLab must look at the answer itself.
- One hidden word per route is not enough: `repr(error)` hid the folder and still showed the error class.
- None of the three older recipes finds these routes, because they use the logged-in user.

## Review Focus

1. **The student shows less, but still something internal**, such as the error class. The result must be `not_fixed`. Test in Task 4.
2. **The student removes the handler.** Nothing leaks, but the app crashes with 500, so the result must be `app_broken`. Test in Task 4.
3. **The student moves the error to a response header.** It is still a leak. Test in Task 2.
4. **An easy lab in the user's own project.** It must still work, with the login bug. Test in Task 4.
5. **The user asks for this bug in their own project.** Today's message would say "use the level easy", which is wrong here. Test in Task 4.

## File Structure

```text
sample_apps/{shop,clinic,school}/app/routers/<new>.py   three routes each
sample_apps/{shop,clinic,school}/app/partner.py         a pretend outside service that always fails
sample_apps/failures.json                               requests and hidden words, never copied into a lab
scripts/plab/recipes/leaking_error.py                   the new recipe
scripts/plab/recipes/base.py                            Reply, and hidden words in Visit
scripts/{probe.py,plab/runner.py,plab/lab.py}, the three older recipes
```

---

### Task 1: Failing routes in the sample apps

**Files:**
- Create: one router and `partner.py` per app, `sample_apps/failures.json`
- Modify: `sample_apps/*/app/main.py`, `sample_apps/*/app/database.py`, `sample_apps/*/tests/test_app.py`
- Test: `tests/test_sample_apps.py`

| App | Opens a missing file | Reads a missing table | Calls the pretend service |
| --- | --- | --- | --- |
| shop | `/receipts/{year}` | `/returns/{year}` | `/deliveries/{year}` |
| clinic | `/lab-reports/{year}` | `/visits/{year}` | `/insurance/{year}` |
| school | `/certificates/{year}` | `/exams/{year}` | `/buses/{year}` |

For 2026 each route returns data for the logged-in user. For any other year it fails inside, writes the error to the log, and answers 503 with a short message of its own. The pretend service raises `ConnectionError` with an invented internal host name.

```python
    except OSError as error:
        logger.warning("Receipt failed: %s", error)
        raise HTTPException(status_code=503, detail="Receipts are not available right now")
```

**Interfaces:**
- Produces `failures.json`, keyed by app and then by route function:

```json
{
  "shop": {
    "get_receipt": {
      "headers": {"Authorization": "Bearer alice-token"},
      "works": "/receipts/2026",
      "fails": "/receipts/2019",
      "hidden": ["shop-data", "Errno", "No such file", "FileNotFoundError"]
    }
  }
}
```

- [ ] **Step 1:** Write failing tests, run for each app:
  - `test_failures_match_the_app`: for each of the 3 entries, `works` gives 200, `fails` gives 503 without a hidden word, and `fails` gives 401 without the headers.
  - `test_failing_routes_fit_no_older_recipe`: the older recipes still find 4, 3 and 3 candidates.
- [ ] **Step 2:** Run them. Expected: fail.
- [ ] **Step 3:** Add the routes and `failures.json`. In each app's own tests, check that 2026 works and that 2019 gives 503. Do not test the message there: that test would catch the bug, so the route could not be used for a lab.
- [ ] **Step 4:** Run all tests. Expected: pass, including the clean scan. Commit: `add routes that can fail to the sample apps`.

---

### Task 2: Let the probe look for hidden words

This changes no behavior for the three older bugs.

**Files:**
- Modify: `scripts/plab/recipes/base.py`, the three recipes, `scripts/probe.py`, `scripts/plab/runner.py`, `scripts/plab/lab.py`
- Test: `tests/test_runner.py`, the three recipe tests

**Interfaces:**

```python
@dataclass(frozen=True)
class Visit:
    headers: dict[str, str]
    url: str = ""
    hidden: tuple[str, ...] = ()   # words that must not appear in the answer

@dataclass(frozen=True)
class Reply:
    status: int                    # 0 if the route was not found
    leaked: bool = False           # whether a hidden word was in the body or a header
```

- `ProbeResult.statuses` becomes `ProbeResult.replies: tuple[Reply, ...]`.
- `is_safe`, `is_open` and `still_works` take `replies: tuple[Reply, ...]`. The older recipes read only `status`.
- The comparison ignores upper and lower case.

- [ ] **Step 1:** Write failing tests: `test_hidden_word_in_body`, `test_hidden_word_in_header`, `test_hidden_word_ignores_case`, `test_no_hidden_word`, and `test_answer_text_is_not_returned`, which checks that the probe's output does not contain the body.
- [ ] **Step 2:** Run them. Expected: fail.
- [ ] **Step 3:** Implement. In existing tests, change only how replies are written.
- [ ] **Step 4:** Run all tests. Expected: pass. Commit: `let the probe look for hidden words`.

---

### Task 3: Leaking-error recipe

**Files:**
- Create: `scripts/plab/recipes/leaking_error.py`
- Test: `tests/test_leaking_error.py`

As in the last plan, the recipe joins `RECIPES` in the next task, so every commit passes all tests.

**Values:**
- `id="leaking-error"`, `title="Error message reveals internal details"`, `level="easy"`, `needs_sample=True`, `owasp="A10:2025 Mishandling of Exceptional Conditions (CWE-209)"`
- `briefing="A tester says that an error message told them something about how the app works inside."`
- `open_message="The app works, but an error message still tells visitors about the inside of the app."`
- `broken_message="The app starts, but a request that worked before now fails, or a failure is no longer handled."`
- `real_problem="In {file}, the route function {function} seems to show visitors the text of an internal error."`
- Hints:
  1. `Think about what visitors see when something goes wrong. The problem is somewhere in "{area}".`
  2. `Compare what {file} and the rest of the app send back after an error. One answer says too much.`
  3. `An error has two readers: the developer and the visitor. Ask which details each of them needs, and where each should find them.`
- `lesson`: the route sent the text of an internal error to the visitor. Such text can contain folders, table names and server names, which help an attacker.
- `prevention`: write the error to the log, and send a short message of your own. Add a test that makes the route fail and checks the message.

**What counts as a match:** a GET route with exactly one `except ... as NAME` handler. The handler uses `NAME` at least once, and contains exactly one `raise HTTPException(...)` whose `detail` is a plain string. `plant` replaces only that string:

| Before | After |
| --- | --- |
| `detail="Receipts are not available right now"` | `detail=str(error)` |

The `detail` may also be the second positional argument. Requiring that `NAME` is already used keeps `as error` from pointing at the bug.

| `visits`, in order | Hidden words |
| --- | --- |
| 1. `fails` without login | none |
| 2. `works` | none |
| 3. `fails` | `hidden` |

| Rule | Meaning |
| --- | --- |
| `is_safe` | visit 1 is 401 or 403, and visit 3 did not leak |
| `is_open` | visit 1 is 2xx, or visit 3 leaked |
| `still_works` | visit 2 is 200, and visit 3 is neither 500 nor 0 |

- [ ] **Step 1:** Write failing tests:

| Test name | Input | Expected |
| --- | --- | --- |
| `test_finds_sample_app_routes` | each sample app | its 3 failing routes |
| `test_plants` | keyword and positional `detail`, CRLF, a Nepali message | only the string changes |
| `test_plants_after_disguise` | each sample app after `disguise` | `plant` works, and uses the handler's current name |
| `test_skips_other_handlers` | no `as`, an unused name, two handlers, two raises, a `detail` that is not a plain string, POST | no candidate |
| `test_rules` | every row under "Facts already checked", a removed login, and all zeros | as described there |

- [ ] **Step 2:** Run them. Expected: fail.
- [ ] **Step 3:** Implement with `ast` and `byte_range`.
- [ ] **Step 4:** Run the tests. Expected: all pass. Commit: `add leaking error recipe`.

---

### Task 4: Grade the new bug

**Files:**
- Modify: `scripts/plab/recipes/__init__.py`, `scripts/plab/lab.py`, `docs/student-test/results.md`
- Test: `tests/test_create_lab.py`, `tests/test_check.py`, `tests/test_sample_apps.py`

**Interfaces:**
- The `level_needs_sample` message becomes: `This kind of lab works only in the sample apps, because PatchLab needs to know their users and records. Choose shop, clinic or school. For your own project, use the level easy without --recipe.`

- [ ] **Step 1:** Write failing tests:
  - `test_every_route_makes_a_valid_lab`: now 13 candidates per app, all valid.
  - `test_easy_can_choose_either_bug`, for a sample app.
  - `test_own_project_gets_the_login_bug`: `--project` with `--level easy`, and with no level.
  - `test_leaking_error_needs_sample`: the new message, and no lab is created.
  - `test_requests_are_not_in_the_lab`, also for `failures.json` and its hidden words.
  - For a leaking-error lab: `test_own_message_passes`, `test_unchanged_error_is_not_fixed`, `test_error_class_is_not_fixed`, `test_removed_handler_is_app_broken`, `test_review_explains_leak`.
- [ ] **Step 2:** Run them. Expected: fail.
- [ ] **Step 3:** Implement. Tests that need the login bug in a sample app now ask for `missing-login-check`. Add a "Bug" column to the student result sheet, because easy labs now differ.
- [ ] **Step 4:** Run all tests and `claude plugin validate . --strict`. Expected: pass. Commit: `add leaking error labs`.

---

### Task 5: Release 0.4.0

**Files:**
- Modify: `.claude-plugin/plugin.json`, `README.md`, `DESIGN.md`

- [ ] **Step 1:** In Claude Code, with `claude --plugin-dir .`, complete one leaking-error lab: start, three hints, a fix that shows the error class, a fix that removes the handler, a correct fix, review.
- [ ] **Step 2:** Update the README: the bug table, 39 labs instead of 30, how this bug is tested, and the limits below. Search the whole README for old counts and "Planned". Update `DESIGN.md`. Set the version to `0.4.0`.
- [ ] **Step 3:** Run all tests on Python 3.10 and 3.13, push, and confirm that GitHub Actions passes on Windows and Ubuntu. Commit: `release 0.4.0`.

## Known limits of this plan

- PatchLab looks for a fixed list of words. An answer that describes the inside of the app in other words would pass.
- `/patchlab:scan` does not look for leaking errors.

## Not in this plan

The two hard bugs, leaking errors in the user's own projects, and debug mode or tracebacks.
