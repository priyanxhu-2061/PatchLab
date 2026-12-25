# Expired Login Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (recommended) or superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Release PatchLab 0.6.0 with the last bug in the design, at hard level: an expired login token is still accepted.

**Architecture:** Each sample app gets signed login tokens that end at a set time, and three login functions that check them. A new recipe removes the time check from one of these functions. The bug is in a login function and not in a route, so the probe must also work without a route function. PatchLab signs fresh tokens for every probe, because "just expired" depends on the current time.

**Tech Stack:** As in `PLAN.md`. Tokens use `hmac`, `base64`, `json` and `time` from the standard library.

**Spec:** `DESIGN.md`

## Global Constraints

- The Global Constraints in `PLAN.md` still apply, including Windows support and no answer in the output of `start`, `hint` or `check`.
- Version: `0.6.0`. Level: `hard`.
- Labs with this bug use the sample apps only. PatchLab signs tokens only with the demo keys of its own sample apps. It never reads a key from, or makes a token for, the user's own project.
- The demo keys say in their text that they are for a sample app. Tokens are never printed or stored.
- Tests never wait for a token to expire.
- Labs made with earlier versions must still work with `hint`, `check` and `review`.

## Facts already checked

A throwaway test added signed tokens and two login functions to a copy of the shop app. It planted the bug after disguise and tried several fixes, on a computer set to Nepal time (5:45 ahead of UTC). "Forged" has a wrong signature.

| Copy | No token | Forged | Ends in 10 min | Ended 10 min ago | Ended a year ago | Wanted verdict |
| --- | --- | --- | --- | --- | --- | --- |
| Clean | 401 | 401 | 200 | 401 | 401 | |
| Planted | 401 | 401 | 200 | **200** | **200** | `not_fixed` |
| Correct fix | 401 | 401 | 200 | 401 | 401 | `passed` |
| Fix mixes local time and UTC | 401 | 401 | 200 | **200** | 401 | `not_fixed` |
| Comparison the wrong way round | 401 | 401 | **401** | 200 | 200 | `app_broken` |
| Refuses everyone | 401 | 401 | **401** | 401 | 401 | `app_broken` |
| Signature check removed | 500 | **200** | 200 | 200 | 200 | `not_fixed` |

- A token from last year is not enough: the clock mistake would pass. The expired token must have ended only minutes ago.
- West of UTC, the same clock mistake refuses the token that is still good, so the verdict is `app_broken`. On a computer set to UTC the mistake has no effect, and cannot be noticed.
- None of the five older recipes, and not the scan, finds these routes or functions.

## Review Focus

1. **The student mixes local time and UTC.** On a computer ahead of UTC, the result must be `not_fixed`. Test in Task 3, with a set time zone, on Linux only.
2. **The student breaks the signature check while fixing the time.** The result must be `not_fixed`. Test in Task 4.
3. **The app does not start after an edit.** `check` hides an error message that contains the answer's route. For this bug the route is empty, and an empty text is "in" every message, so every useful message would be hidden. Test in Task 2.
4. **The student moves the time check into `read_token`,** which all login functions share. This is a good fix, so it must pass. Test in Task 4.
5. **The lab is checked days after it was made.** Tokens must be made at check time, not at start. Test in Task 3.

## File Structure

```text
sample_apps/{shop,clinic,school}/app/sessions.py        tokens and three login functions
sample_apps/{shop,clinic,school}/app/routers/<new>.py   one route for each login function
sample_apps/sessions.json                               demo keys and requests, never copied into a lab
scripts/plab/recipes/expired_login.py                   the new recipe
scripts/plab/{runner,lab}.py, scripts/probe.py          probing without a route function
```

---

### Task 1: Logins that end, in the sample apps

**Files:**
- Create: `sample_apps/*/app/sessions.py`, one router per app, `sample_apps/sessions.json`
- Modify: `sample_apps/*/app/main.py`, `sample_apps/*/tests/test_app.py`
- Test: `tests/test_sample_apps.py`

| App | Login functions | Header and route | Style of the time check |
| --- | --- | --- | --- |
| shop | `browser_user`, `phone_user`, `courier_user` | `X-Session` `/basket`; `X-Phone-Token` `/phone/home`; `X-Courier-Token` `/courier/stops` | own `if` |
| clinic | `desk_user`, `tablet_user`, `visiting_user` | `X-Desk-Session` `/desk/today`; `X-Tablet-Token` `/tablet/rounds`; `X-Visitor-Pass` `/visiting/notice` | `or` in the "not logged in" check |
| school | `web_user`, `parent_user`, `exam_user` | `X-Web-Session` `/web/news`; `X-Parent-Link` `/parents/letter`; `X-Exam-Pass` `/exam-room/rules` | own `if` |

`sessions.py` has `make_token(name, kind, seconds)`, `read_token(token, kind)` and the login functions. A token is `base64(JSON).signature`, where the JSON holds `name`, `kind` and `expires`, and the signature is HMAC-SHA256 in hex. `read_token` returns `None` for a missing, forged or wrong-kind token, and never raises.

```python
    if session["expires"] <= time.time():
        raise HTTPException(status_code=401, detail="Please log in again")
```

**Interfaces:**
- Produces `sessions.json`, keyed by app:

```json
{
  "shop": {
    "key": "demo-key-for-the-sample-shop",
    "logins": {
      "browser_user": {"kind": "browser", "name": "alice", "header": "X-Session", "path": "/basket"}
    }
  }
}
```

- [x] **Step 1:** Write failing tests, run for each app:
  - `test_sessions_match_the_app`: for each of the 3 logins, a token signed by the test with `key` gives 200 if it ends in 10 minutes and 401 if it ended 10 minutes ago. No token, a forged token, and a token of another kind give 401.
  - `test_session_routes_fit_no_older_recipe`: the older recipes still find 4, 3, 3, 3 and 3 candidates.
- [x] **Step 2:** Run them. Expected: fail.
- [x] **Step 3:** Add the files. In each app's own tests, check that a good token works, and that a missing and a forged token give 401. Do not test an expired token there: that test would catch the bug, so the function could not be used for a lab.
- [x] **Step 4:** Run all tests. Expected: pass, including the clean scan. Commit: `add logins that end to the sample apps`.

---

### Task 2: Probe without a route function

This changes no behavior for the five older bugs.

**Files:**
- Modify: `scripts/probe.py`, `scripts/plab/lab.py`, `scripts/plab/workspace.py`, `scripts/plab/recipes/missing_owner_check.py`
- Test: `tests/test_runner.py`, `tests/test_check.py`

**Interfaces:**
- If every visit has its own URL, the probe sends them even when no route has the candidate's function name. `ProbeResult.path` is then empty.
- `_grade` ignores empty names when it looks for the answer in an error message.
- `remove_condition(source: bytes, check: ast.If) -> bytes` and `last_condition(test: ast.expr) -> ast.expr` move from the owner recipe to `workspace.py`, because two recipes need them now.

- [x] **Step 1:** Write failing tests: `test_probe_without_route_function`, `test_missing_route_is_still_noticed` for a visit without a URL, and `test_error_message_is_shown_without_a_path`, in which an answer with an empty path and an app with a syntax error in another file still gives the helpful message.
- [x] **Step 2:** Run them. Expected: fail.
- [x] **Step 3:** Implement.
- [x] **Step 4:** Run all tests. Expected: pass. Commit: `let the probe work without a route function`.

---

### Task 3: Expired-login recipe

**Files:**
- Create: `scripts/plab/recipes/expired_login.py`
- Test: `tests/test_expired_login.py`

As before, the recipe joins `RECIPES` in the next task.

**Values:**
- `id="expired-login"`, `title="Expired login is still accepted"`, `level="hard"`, `needs_sample=True`, `owasp="A07:2025 Authentication Failures (CWE-613)"`
- `briefing="A user says that an old device still opens their account, long after its login should have ended."`
- `open_message="The app works, but a login that should be refused still gets in."`
- `broken_message="The app starts, but a user with a good login can no longer get in."`
- `real_problem="In {file}, the function {function} seems to check when a login ends, but it accepted one that had ended."`
- Hints:
  1. `A login can be real and still be too old. The problem is somewhere in "{area}".`
  2. `Compare how the login functions in {file} decide whether to let someone in. One asks fewer questions.`
  3. `A signature shows who made a token. It does not show that the token is still good. Ask what each token says about time, and who reads it.`
- `lesson`: the function checked that the token was real, but not that it was still good, so a stolen or forgotten token worked forever.
- `prevention`: check the end time in one place that every login uses, such as the function that reads the token. Compare times in the same zone; `time.time()` avoids the question. Add a test with a token that ended a minute ago.

**What counts as a match:** a function that is not a route, with exactly one time check. A time check is an `if` without `else`, whose only statement raises a login error (401 or 403), and whose condition, or the last part of whose `or`, compares something with `time.time()` using `<`, `<=`, `>` or `>=`. `plant` removes it with `remove_condition`.

`visits` signs its tokens when it is called. In order:

| Visit | Token |
| --- | --- |
| 1 | none |
| 2 | ends in 10 minutes, with a wrong signature |
| 3 | ends in 10 minutes |
| 4 | ended 10 minutes ago |

| Rule | Meaning |
| --- | --- |
| `is_safe` | visits 1, 2 and 4 are 401 or 403 |
| `is_open` | visit 1, 2 or 4 is 2xx |
| `still_works` | visit 3 is 200 |

- [x] **Step 1:** Write failing tests:

| Test name | Input | Expected |
| --- | --- | --- |
| `test_finds_sample_app_functions` | each sample app | its 3 login functions |
| `test_plants` | both styles, the comparison in either direction, CRLF, a Nepali comment | only the time check is gone |
| `test_plants_after_disguise` | each sample app after `disguise` | `plant` works for every candidate |
| `test_skips_other_functions` | a route, two time checks, an `else`, a 500 instead of 401, a comparison without `time.time()` | no candidate |
| `test_tokens_are_fresh` | `visits` with `time.time` set to two different days | the end times move with it |
| `test_clock_mistake_is_noticed` | the clock mistake in a lab copy, with `TZ=Asia/Kathmandu` | not safe. Skipped on Windows, which ignores this setting |
| `test_rules` | every row under "Facts already checked", and all zeros | as described there |

- [x] **Step 2:** Run them. Expected: fail.
- [x] **Step 3:** Implement.
- [x] **Step 4:** Run the tests. Expected: all pass. Commit: `add expired login recipe`.

---

### Task 4: Grade the new bug

**Files:**
- Modify: `scripts/plab/recipes/__init__.py`
- Test: `tests/test_create_lab.py`, `tests/test_check.py`, `tests/test_sample_apps.py`

- [x] **Step 1:** Write failing tests:
  - `test_every_route_makes_a_valid_lab`: now 19 candidates per app, all valid.
  - `test_level_can_choose_either_bug`, also for hard.
  - `test_requests_are_not_in_the_lab`, also for `sessions.json` and its paths.
  - For an expired-login lab: `test_time_check_passes`, `test_time_check_in_shared_function_passes`, `test_missing_time_check_is_not_fixed`, `test_reversed_time_check_is_app_broken`, `test_removed_signature_check_is_not_fixed`, `test_review_explains_expired_login`.
- [x] **Step 2:** Run them. Expected: fail.
- [x] **Step 3:** Implement. The test that expects one briefing for `--level hard` now asks for its recipe.
- [x] **Step 4:** Run all tests and `claude plugin validate . --strict`. Expected: pass. Commit: `add expired login labs`.

---

### Task 5: Release 0.6.0

**Files:**
- Modify: `.claude-plugin/plugin.json`, `README.md`, `DESIGN.md`

- [x] **Step 1:** In Claude Code, with `claude --plugin-dir .`, complete one expired-login lab: start, three hints, a reversed time check, a fix that breaks the signature check, a correct fix, review.
- [x] **Step 2:** Update the README: the bug table without "Planned", 57 labs instead of 48, how this bug is tested, and the limits below. Search the whole README for old counts. Update `DESIGN.md`: all six bugs are done. Set the version to `0.6.0`.
- [x] **Step 3:** Run all tests on Python 3.10 and 3.13, push, and confirm that GitHub Actions passes on Windows and Ubuntu. Commit: `release 0.6.0`.

## Known limits of this plan

- On a computer set to UTC, a fix that mixes local time and UTC passes, because the two are equal there.
- A fix that breaks the signature check gets `app_broken` in practice, because the sample apps' own tests notice a forged login first. Without those tests it would be `not_fixed`.
- PatchLab checks only that an old login is refused. It does not check logging out, or changing a stolen key.
- `/patchlab:scan` does not look for this bug.

## Not in this plan

JWT libraries, labs with this bug in the user's own projects, the plugin icon, and the plugin directory.
