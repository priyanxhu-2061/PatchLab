# Missing Owner Check Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (recommended) or superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Release PatchLab 0.2.0 with a second bug, at medium level: a logged-in user can open another user's record.

**Architecture:** A new recipe removes one owner check from a GET route. Each recipe now decides which visits prove that a route is safe, so the runner and the lab code stop assuming that the bug is a missing login. The test users and their records live in one file that is never copied into a lab.

**Tech Stack:** As in `PLAN.md`: Python 3.10+ standard library, pytest, FastAPI for the sample apps.

**Spec:** `DESIGN.md`

## Global Constraints

- The Global Constraints in `PLAN.md` still apply, including one JSON object per command, Windows support and no answer in the output of `start`, `hint` or `check`.
- Version: `0.2.0`.
- Medium labs use the sample apps only. PatchLab cannot know two real users and their records in someone's own project.
- Labs made with 0.1.0 must still work with `hint`, `check` and `review`.
- The login bug keeps its current behavior and its tests.

## Facts already checked

A throwaway test added two routes to a copy of the shop app and removed their owner checks, after disguise:

| Copy | No login, Bob's order | Alice, her own order | Alice, Bob's order |
| --- | --- | --- | --- |
| Clean | 401 | 200 | 404 |
| Planted | 401 | 200 | **200** |

- Both forms in Task 3 could be cut out and left valid Python.
- Disguise renames the record variable, so `plant` must find the check by its shape and the login parameter, never by the record's name.
- The new routes are not candidates for the login bug, because they use the logged-in user.

## Review Focus

1. **A fix locks out the owner.** The result must be `app_broken`, even without help from the app's own tests. Test in Task 4.
2. **A fix removes the login check but adds the owner check.** The result must not be `passed`. Test in Task 4.
3. **A lab made with 0.1.0 is checked after the update.** It must still work. Test in Task 2.
4. **A student answers 403 instead of 404.** Both are correct. Test in Task 4.
5. **The user asks for a medium lab in their own project.** PatchLab must explain why not and offer a sample app. Test in Task 4.

## File Structure

```text
scripts/plab/recipes/base.py              Visit, and three new Recipe methods
scripts/plab/recipes/missing_owner_check.py   the new recipe
scripts/plab/recipes/missing_login_check.py   implements the new methods
scripts/plab/{lab,runner,store}.py, scripts/{patchlab,probe}.py
sample_apps/visitors.json                 test users and records, never copied into a lab
sample_apps/{shop,clinic,school}/         three new routes each
```

---

### Task 1: Routes with owners in the sample apps

**Files:**
- Modify: `sample_apps/*/app/data.py`, `sample_apps/*/app/routers/*.py`, `sample_apps/*/tests/test_app.py`
- Create: `sample_apps/visitors.json`
- Test: `tests/test_sample_apps.py`

| App | New GET routes | Owner | Style |
| --- | --- | --- | --- |
| shop | `/orders/{order_id}`, `/orders/{order_id}/invoice`, `/addresses/{address_id}` | customer | own `if` |
| clinic | `/appointments/{appointment_id}`, `/notes/{note_id}`, `/referrals/{referral_id}` | doctor | `or` in the "not found" check |
| school | `/grades/{grade_id}`, `/essays/{essay_id}`, `/messages/{message_id}` | student | own `if` |

Every new route answers 404 for a missing record and for someone else's record. Add a second user where an app has only one of that kind: a doctor in the clinic and a student in the school. The school's new routes depend on `get_account`, not on `require_teacher`.

**Interfaces:**
- Produces `visitors.json`, keyed by app and then by route function:

```json
{
  "shop": {
    "get_order": {
      "headers": {"Authorization": "Bearer alice-token"},
      "own": "/orders/1",
      "other": "/orders/3"
    }
  }
}
```

- [x] **Step 1:** Write failing tests, run for each app:
  - `test_visitors_match_the_app`: for each of the 3 entries, `own` with `headers` gives 200, `other` with `headers` gives 404, and `other` without headers gives 401.
  - `test_owner_routes_are_not_login_candidates`: the login recipe still finds exactly 4 candidates.
- [x] **Step 2:** Run them. Expected: fail.
- [x] **Step 3:** Add the routes, the data and `visitors.json`. Add one test per route to the app's own tests, in which the owner reads their record. Do not test there that other users are refused, because such a route cannot be used for a lab.
- [x] **Step 4:** Run all tests. Expected: pass, including `test_clean_sample_apps` for the scan. Commit: `add records with owners to the sample apps`.

---

### Task 2: Let each recipe decide what is safe

This changes no behavior. It moves the login rules out of `runner.py` and `lab.py`.

**Files:**
- Modify: `scripts/plab/recipes/base.py`, `missing_login_check.py`, `scripts/plab/runner.py`, `scripts/probe.py`, `scripts/plab/lab.py`, `scripts/plab/store.py`
- Test: `tests/test_missing_login_check.py`, `tests/test_runner.py`, `tests/test_check.py`

**Interfaces:**
- Produces, in `base.py`:

```python
@dataclass(frozen=True)
class Visit:
    headers: dict[str, str]
    url: str = ""        # empty: the route's own path, with 1 for every parameter

class Recipe(Protocol):  # in addition to the current members
    open_message: str    # what check says for not_fixed
    real_problem: str    # what start says when the original is already open; uses {file} and {function}
    def visits(self, candidate: Candidate, sample: str) -> tuple[Visit, ...]: ...
    def is_safe(self, statuses: tuple[int, ...]) -> bool: ...
    def is_open(self, statuses: tuple[int, ...]) -> bool: ...
    def still_works(self, statuses: tuple[int, ...]) -> bool: ...
```

- `probe(python, root, candidate, scratch, visits, path="") -> ProbeResult`. `statuses` has one entry per visit, and only zeros if the route is not found. `ProbeResult.protected` is removed.
- `LabState` gets `sample: str = ""`: the sample app's name, or empty for the user's own project. The default keeps 0.1.0 labs readable.

| `MissingLoginCheck` | Value |
| --- | --- |
| `visits` | no headers; `Authorization: Bearer patchlab-invalid` |
| `is_safe` | every status is 401 or 403 |
| `is_open` | any status is 2xx |
| `still_works` | always true, because the app's own tests cover this |
| `open_message`, `real_problem` | the current texts from `lab.py` |

- [x] **Step 1:** Write failing tests:
  - `test_login_rules`: `(401, 403)` is safe; `(401, 200)` is open and not safe; `(0, 0)` and `(500, 500)` are neither.
  - `test_visits_with_their_own_url`: `probe` with `Visit({}, "/items/7/x")` calls that address.
  - `test_state_from_first_release_is_readable`: a state file without `sample` loads, and `check` gives `not_fixed`.
- [x] **Step 2:** Run them. Expected: fail.
- [x] **Step 3:** Implement. Change existing tests only where they use `result.protected` or call `probe` directly.
- [x] **Step 4:** Run all tests. Expected: pass. Commit: `let recipes define their own checks`.

---

### Task 3: Missing-owner-check recipe

**Files:**
- Create: `scripts/plab/recipes/missing_owner_check.py`
- Modify: `scripts/plab/recipes/__init__.py`, `scripts/plab/login.py` (move `_remove` here as `remove_item` if both recipes need it)
- Test: `tests/test_missing_owner_check.py`

**Values:**
- `id="missing-owner-check"`, `title="Missing owner check"`, `level="medium"`, `owasp="A01:2025 Broken Access Control (CWE-639)"`
- `briefing="A user says they opened a record that belongs to someone else."`
- `open_message="The app works, but a user can still open someone else's record."`
- Hints:
  1. `Imagine two users who are both logged in. The problem is somewhere in "{area}".`
  2. `Compare how the routes in {file} and the rest of the app use the logged-in user. One is treated differently.`
  3. `A login shows who the visitor is. It does not show that the record is theirs. Ask where each route compares the two.`
- `lesson`: the route checked that the visitor was logged in, but not that the record was theirs, so changing the number in the address opened other people's records.
- `prevention`: look records up by ID and owner together, for example `find_order(order_id, owner=user)`, and add a test in which one user asks for another user's record.

**What counts as an owner check:** a GET route with a path parameter and a login parameter that it uses. In its body, an `if` without `else`, whose only statement raises `HTTPException` with 403 or 404, in one of two forms:

| Form | Before | After |
| --- | --- | --- |
| `guard` | `if order["owner"] != user["name"]: raise ...` | the whole `if` is gone, with its lines |
| `condition` | `if order is None or order["owner"] != user["name"]: raise ...` | `if order is None: raise ...` |

The comparison must be a single `!=` with the login parameter on exactly one side. It must be the whole condition, or the last part of an `or`. Skip routes with more than one owner check.

| `visits` | `is_safe` | `is_open` | `still_works` |
| --- | --- | --- | --- |
| other's record without login; own record; other's record | first is 401 or 403, third is 403 or 404 | first or third is 2xx | second is 200 |

`visits` reads `visitors.json` by app and `candidate.function`. It returns an empty tuple when there is no entry.

- [x] **Step 1:** Write failing tests:

| Test name | Input | Expected |
| --- | --- | --- |
| `test_finds_sample_app_routes` | each sample app | its 3 new routes, in the form from Task 1 |
| `test_plants_guard` | the first example, with CRLF and Nepali comments around it | only the lines of the `if` are gone |
| `test_plants_condition` | the second example | exactly `if order is None:` |
| `test_attribute_style` | `if order.owner_id != user.id:` | found |
| `test_finds_check_after_disguise` | sample app after `disguise` | `plant` still works for every candidate |
| `test_skips_unrelated_checks` | `if order is None`, `if user["role"] != "admin"`, `if limit != user["limit"]` without a path parameter | no candidate |
| `test_skips_else_and_two_checks` | `if ... else`, or two owner checks | no candidate |
| `test_only_get_routes` | the same check in a DELETE route | no candidate |
| `test_owner_rules` | `(401, 200, 404)`; `(401, 200, 200)`; `(401, 404, 404)`; `(200, 200, 404)` | safe and works; open; does not work; open |

- [x] **Step 2:** Run them. Expected: fail. For the role check, note that `"admin"` is a constant: the other side must not be one.
- [x] **Step 3:** Implement with `ast` and byte offsets, as in the login recipe.
- [x] **Step 4:** Run the tests. Expected: all pass. Commit: `add missing owner check recipe`.

---

### Task 4: Choose a level, and grade the new bug

**Files:**
- Modify: `scripts/plab/lab.py`, `scripts/patchlab.py`, `skills/start/SKILL.md`, `skills/check/SKILL.md`
- Test: `tests/test_create_lab.py`, `tests/test_check.py`, `tests/test_sample_apps.py`, `tests/test_skills.py`

**Interfaces:**
- Command: `start ... [--level easy|medium]`. The default is `easy`. `--recipe` decides the level by itself, and both together give `bad_arguments` if they disagree.
- `trial` tests every recipe. For the user's own projects it skips medium recipes.
- New code: `level_needs_sample`, for a medium lab with `--project`.

- [x] **Step 1:** Write failing tests:
  - `test_default_level_is_easy` and `test_medium_level`: `start --sample shop --level medium` returns `"level": "medium"` and the new briefing.
  - `test_medium_needs_sample`: with `--project`, returns `level_needs_sample` and creates no lab.
  - `test_every_route_makes_a_valid_lab`: now 7 candidates per app, all valid.
  - `test_visitors_are_not_in_the_lab`: no file in the lab, and no output of `start`, `hint` or `check`, contains `visitors.json` or a test address.
  - For a medium lab: `test_owner_fix_passes` with 404, and again with 403; `test_unchanged_owner_lab_is_not_fixed`; `test_locking_out_the_owner_is_app_broken`; `test_removed_login_is_not_fixed`; `test_review_explains_owner_check`.
- [x] **Step 2:** Run them. Expected: fail.
- [x] **Step 3:** Implement. In `_grade`, a false `still_works` gives `app_broken` with the message `The app starts, but a user can no longer open their own record.` In the start skill, accept `easy` or `medium` next to the app name, and change `argument-hint` to `"[shop, clinic, school or project folder] [easy or medium]"`.
- [x] **Step 4:** Run all tests and `claude plugin validate . --strict`. Expected: pass. Commit: `add medium labs`.

---

### Task 5: Release 0.2.0

**Files:**
- Modify: `.claude-plugin/plugin.json`, `README.md`, `DESIGN.md`

- [x] **Step 1:** In Claude Code, with `claude --plugin-dir .`, complete one medium lab: start, all three hints, a wrong fix, a fix that locks out the owner, a correct fix, review.
- [x] **Step 2:** Update the README: the bug table, 21 labs instead of 12, `--level`, `level_needs_sample`, and the limit that medium labs use sample apps only. Update the bug catalogue and Known limits in `DESIGN.md` the same way. Set the version to `0.2.0`.
- [x] **Step 3:** Run all tests on Python 3.10 and 3.13, push, and confirm that GitHub Actions passes on Windows and Ubuntu. Commit: `release 0.2.0`.

## Known limits of this plan

- `check` looks at status codes. A fix that answers 200 with an empty body counts as not fixed.
- `/patchlab:scan` still looks only for missing login checks. Finding missing owner checks in real code is much less certain, so it needs its own plan.

## Not in this plan

The other four bugs, medium labs in the user's own projects, and testing with students.
