# Unprotected Field Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (recommended) or superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Release PatchLab 0.5.0 with the first hard bug: a user can set a field that they should not control, such as `role`.

**Architecture:** Each sample app gets three pages that a user can read with GET and change with PATCH. The clean PATCH route saves only a list of allowed fields. A new recipe removes that list. To prove the bug, PatchLab sends a change and then reads the page again, so a visit can now have its own method and JSON body.

**Tech Stack:** As in `PLAN.md`. The models use pydantic, which FastAPI already installs.

**Spec:** `DESIGN.md`

## Global Constraints

- The Global Constraints in `PLAN.md` still apply, including Windows support and no answer in the output of `start`, `hint` or `check`.
- Version: `0.5.0`. New level: `hard`.
- Labs with this bug use the sample apps only.
- PATCH requests go only to the in-process test client. Each probe runs in a new process, and the changed data is only in memory, so no change survives a check.
- PatchLab still keeps only the status code and whether a word was found, not the text of an answer.
- Labs made with earlier versions must still work with `hint`, `check` and `review`.

## Facts already checked

A throwaway test added `/profile` to a copy of the shop app, with the fields `city`, `phone`, `role` and `credit`. It planted the bug after disguise and tried five fixes. Every row answered 401 without a login.

| Copy | Ordinary change is saved | `role` changed | `credit` changed | Wanted verdict |
| --- | --- | --- | --- | --- |
| Clean: `include={"city", "phone"}` | yes | no | no | |
| Planted: no `include` | yes | **yes** | **yes** | `not_fixed` |
| `exclude={"role"}` | yes | no | **yes** | `not_fixed` |
| `exclude={"role", "credit"}` | yes | no | no | `passed` |
| Both fields removed from the model | yes | no | no | `passed` |
| Both removed, and unknown fields refused | yes, but the attack gets 422 | no | no | `passed` |
| Nothing is saved any more | **no** | no | no | `app_broken` |

- The status is 200 for the clean and the planted copy, so only reading the page again shows the bug.
- Two protected fields per page are needed. With one, blocking just that field would pass.
- Neither the four older recipes nor the scan finds these routes.
- OWASP lists CWE-915 under A08:2025. The categories of the four older recipes were checked in the same way and are correct.

## Review Focus

1. **The student blocks only the field they thought of.** The result must be `not_fixed`. Test in Task 4.
2. **The student refuses the whole request when it has an extra field.** This is a good fix, so it must pass. Test in Task 4.
3. **The student stops saving anything.** The hole is closed, but the result must be `app_broken`. Test in Task 4.
4. **The student changes the page so that it no longer shows the protected fields.** The fields can still be set, but PatchLab would not see it. The app's own tests must check that the page shows them, so the result is `app_broken`. Test in Task 4.
5. **A probe changes data that a later check reads.** Two checks in a row must give the same verdict. Test in Task 4.

## File Structure

```text
sample_apps/{shop,clinic,school}/app/routers/<new>.py   three pages each, with GET and PATCH
sample_apps/changes.json                                requests and words, never copied into a lab
scripts/plab/recipes/unprotected_field.py               the new recipe
scripts/plab/recipes/base.py                            Visit with method and body
scripts/{probe.py,plab/login.py}                        methods other than GET
```

---

### Task 1: Pages that users can change

**Files:**
- Create: one router per app, `sample_apps/changes.json`
- Modify: `sample_apps/*/app/main.py`, `sample_apps/*/app/data.py`, `sample_apps/*/tests/test_app.py`
- Test: `tests/test_sample_apps.py`

| App | Page | Allowed fields | Protected fields |
| --- | --- | --- | --- |
| shop | `/profile` | `city`, `phone` | `role`, `credit` |
| shop | `/subscription` | `box_size`, `note` | `price`, `free_months` |
| shop | `/seller-page` | `headline`, `about` | `verified`, `commission` |
| clinic | `/staff-profile` | `phone`, `languages` | `role`, `licence_checked` |
| clinic | `/shift-request` | `day`, `reason` | `approved`, `extra_pay` |
| clinic | `/room-booking` | `room`, `purpose` | `confirmed`, `priority` |
| school | `/account` | `nickname`, `hobby` | `role`, `fee_discount` |
| school | `/homework` | `title`, `answer` | `score`, `marked_by` |
| school | `/club-request` | `club`, `reason` | `approved`, `leader` |

GET shows the user's own page, with every field. PATCH saves the allowed ones:

```python
    values = changes.model_dump(include={"city", "phone"}, exclude_unset=True)
    page.update(values)
```

Each model has the allowed and the protected fields. A comment on the model says that staff tools use it too, so the protected fields have a reason to be there. The page data is separate from the login data, so an attack never changes who may log in.

**Interfaces:**
- Produces `changes.json`, keyed by app and then by the PATCH function. Words are compared with the JSON text of the page:

```json
{
  "shop": {
    "update_profile": {
      "headers": {"Authorization": "Bearer alice-token"},
      "path": "/profile",
      "change": {"city": "Tansen"},
      "saved": ["Tansen"],
      "attack": {"city": "Tansen", "role": "admin", "credit": 987654},
      "stolen": ["\"role\":\"admin\"", "987654"]
    }
  }
}
```

- [ ] **Step 1:** Write failing tests, run for each app:
  - `test_changes_match_the_app`: for each of the 3 entries, PATCH without the headers gives 401. PATCH with `change` gives 200, and the page then contains `saved`. After `attack`, the page contains nothing from `stolen`. Before any change, it contains nothing from `saved` or `stolen`.
  - `test_attack_covers_every_protected_field`: each `attack` has two fields that `change` does not have.
  - `test_change_routes_fit_no_older_recipe`: the older recipes still find 4, 3, 3 and 3 candidates.
- [ ] **Step 2:** Run them. Expected: fail.
- [ ] **Step 3:** Add the pages and `changes.json`. In each app's own tests, check that a change is saved and that the page shows the protected fields. Do not test an attack there: that test would catch the bug, so the route could not be used for a lab.
- [ ] **Step 4:** Run all tests. Expected: pass, including the clean scan. Commit: `add pages that users can change to the sample apps`.

---

### Task 2: Visits that change something

This changes no behavior for the four older bugs.

**Files:**
- Modify: `scripts/plab/recipes/base.py`, `leaking_error.py`, `scripts/probe.py`, `scripts/plab/login.py`
- Test: `tests/test_runner.py`, `tests/test_leaking_error.py`

**Interfaces:**

```python
@dataclass(frozen=True)
class Visit:
    headers: dict[str, str]
    url: str = ""
    words: tuple[str, ...] = ()     # was `hidden`; words to look for in the answer
    method: str = ""                # empty: the route's own method
    body: dict | None = None        # sent as JSON

@dataclass(frozen=True)
class Reply:
    status: int
    found: bool = False             # was `leaked`
```

- The two fields get neutral names, because a word can now also be a good sign.
- Visits run in order in one process, so a later visit sees what an earlier one changed.
- `get_route(function, method="get")` finds the route decorator for any method.

- [ ] **Step 1:** Write failing tests: `test_visit_with_method_and_body`, `test_later_visit_sees_earlier_change`, `test_each_probe_starts_fresh`, and `test_get_route_for_patch`.
- [ ] **Step 2:** Run them. Expected: fail.
- [ ] **Step 3:** Implement, and rename the fields in the leaking-error recipe and its tests.
- [ ] **Step 4:** Run all tests. Expected: pass. Commit: `let visits change data`.

---

### Task 3: Unprotected-field recipe

**Files:**
- Create: `scripts/plab/recipes/unprotected_field.py`
- Test: `tests/test_unprotected_field.py`

As before, the recipe joins `RECIPES` in the next task.

**Values:**
- `id="unprotected-field"`, `title="User can set protected fields"`, `level="hard"`, `needs_sample=True`, `owasp="A08:2025 Software or Data Integrity Failures (CWE-915)"`
- `briefing="A user's page shows a value that only staff should be able to set. No staff member changed it."`
- `open_message="The app works, but a user can still set a field that only staff should control."`
- `broken_message="The app starts, but a user can no longer save an ordinary change to their own page."`
- `real_problem="In {file}, the route function {function} seems to save fields that a user should not control."`
- Hints:
  1. `A visitor can send more than the form shows. The problem is somewhere in "{area}".`
  2. `Compare how {file} and the rest of the app decide which parts of a change to save. One place decides nothing.`
  3. `A model says which fields exist. It does not say who may change them. Ask where each route decides that.`
- `lesson`: the route saved every field that the visitor sent. The page has fields for staff too, and nothing stopped a user from sending those.
- `prevention`: list the fields that a user may change, or use a separate model that has only those. Listing the forbidden fields is weaker, because a field added later is open until someone remembers it. Add a test that sends a protected field and reads the page again.

**What counts as a match:** a PATCH route with exactly one `.model_dump(...)` call that has an `include` argument, written as a set, list or tuple of plain strings. `plant` removes that argument and one comma, and nothing else.

| `visits`, in order | Words |
| --- | --- |
| 1. PATCH `change`, without login | none |
| 2. PATCH `change` | none |
| 3. GET the page | `saved` |
| 4. PATCH `attack` | none |
| 5. GET the page | `stolen` |

| Rule | Meaning |
| --- | --- |
| `is_safe` | visit 1 is 401 or 403, visit 5 is 200, and nothing from `stolen` was found |
| `is_open` | visit 1 is 2xx, or something from `stolen` was found |
| `still_works` | visits 2, 3 and 5 are 2xx, and `saved` was found in visit 3 |

Visit 4 may have any status, because refusing the whole request is a good fix.

- [ ] **Step 1:** Write failing tests:

| Test name | Input | Expected |
| --- | --- | --- |
| `test_finds_sample_app_routes` | each sample app | its 3 PATCH routes |
| `test_plants` | `include` as the first, last and only argument; a set, list and tuple; several lines; CRLF; a Nepali comment | only the argument and one comma are gone |
| `test_plants_after_disguise` | each sample app after `disguise` | `plant` works for every candidate |
| `test_skips_other_routes` | no `include`, an `include` that is a variable, two `model_dump` calls, GET, POST | no candidate |
| `test_rules` | every row under "Facts already checked", a removed login, and all zeros | as described there |

- [ ] **Step 2:** Run them. Expected: fail.
- [ ] **Step 3:** Implement with `ast` and `byte_range`. The login recipe already removes one item from a comma-separated list. Move that helper to `workspace.py` and use it in both.
- [ ] **Step 4:** Run the tests. Expected: all pass. Commit: `add unprotected field recipe`.

---

### Task 4: Hard labs

**Files:**
- Modify: `scripts/plab/recipes/__init__.py`, `scripts/plab/lab.py`, `skills/start/SKILL.md`
- Test: `tests/test_create_lab.py`, `tests/test_check.py`, `tests/test_sample_apps.py`, `tests/test_skills.py`

- [ ] **Step 1:** Write failing tests:
  - `test_every_route_makes_a_valid_lab`: now 16 candidates per app, all valid.
  - `test_hard_level`: `--level hard` works for a sample app, and gives `level_needs_sample` for a project. The two old tests that expect `bad_arguments` for `hard` now use an invented level.
  - `test_requests_are_not_in_the_lab`, also for `changes.json` and its paths.
  - For a hard lab: `test_allowed_fields_pass`, `test_unprotected_field_is_not_fixed`, `test_blocking_one_field_is_not_fixed`, `test_refusing_extra_fields_passes`, `test_saving_nothing_is_app_broken`, `test_hiding_the_fields_is_app_broken`, `test_two_checks_agree`, `test_review_explains_allowed_fields`.
- [ ] **Step 2:** Run them. Expected: fail.
- [ ] **Step 3:** Implement. In the start skill, accept `hard` and change `argument-hint` to `"[shop, clinic, school or project folder] [easy, medium or hard]"`.
- [ ] **Step 4:** Run all tests and `claude plugin validate . --strict`. Expected: pass. Commit: `add hard labs`.

---

### Task 5: Release 0.5.0

**Files:**
- Modify: `.claude-plugin/plugin.json`, `README.md`, `DESIGN.md`

- [ ] **Step 1:** In Claude Code, with `claude --plugin-dir .`, complete one hard lab: start, three hints, a fix that blocks one field, a fix that saves nothing, a correct fix, review.
- [ ] **Step 2:** Update the README: the bug table, 48 labs instead of 39, the level `hard`, how this bug is tested, and the limits below. The README says that labs use GET routes only, which is no longer true. Search the whole README for old counts and "Planned". Update `DESIGN.md`. Set the version to `0.5.0`.
- [ ] **Step 3:** Run all tests on Python 3.10 and 3.13, push, and confirm that GitHub Actions passes on Windows and Ubuntu. Commit: `release 0.5.0`.

## Known limits of this plan

- A fix that lists the forbidden fields passes, if the list is complete. `review` explains why a list of allowed fields is safer.
- `/patchlab:scan` does not look for this bug.

## Not in this plan

The last hard bug (an expired login token is still accepted), POST and PUT routes, and labs with this bug in the user's own projects.
