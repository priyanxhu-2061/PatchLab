# Raw SQL Query Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (recommended) or superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Release PatchLab 0.3.0 with a third bug, at medium level: a database query is built from raw text (SQL injection).

**Architecture:** Each sample app gets a small in-memory SQLite database and three lookup routes. A new recipe moves one text parameter out of the query's parameters and into the query itself, as an f-string. Five requests to the in-process test client then show whether a visitor's text is run as part of the query. The recipe interface from 0.2.0 stays, with one new message.

**Tech Stack:** As in `PLAN.md`. `sqlite3` is in Python's standard library, so there is nothing new to install.

**Spec:** `DESIGN.md`

## Global Constraints

- The Global Constraints in `PLAN.md` still apply, including Windows support and no answer in the output of `start`, `hint` or `check`.
- Version: `0.3.0`.
- Labs with this bug use the sample apps only, like the other medium bug.
- The database exists only in memory. No lab or test opens a database file or a network connection.
- Labs made with 0.1.0 and 0.2.0 must still work with `hint`, `check` and `review`.

## Facts already checked

A throwaway test added a database and two lookup routes to a copy of the shop app, planted the bug after disguise, and tried three fixes. The records were named `Mug` and `Baker's hat`.

| Copy | No login | `Mug` | `Baker's hat` | `x' OR '1'='1` | `M' \|\| 'ug` | Wanted verdict |
| --- | --- | --- | --- | --- | --- | --- |
| Clean | 401 | 200 | 200 | 404 | 404 | |
| Planted | 401 | 200 | 500 | **200** | **200** | `not_fixed` |
| Fix: refuse the word OR | 401 | 200 | 500 | 400 | **200** | `not_fixed` |
| Fix: refuse quotes | 401 | 200 | **400** | 400 | 400 | `app_broken` |
| Fix: double every quote | 401 | 200 | 200 | 404 | 404 | `passed` |

- One attack is not enough, because refusing the word OR would pass. The second attack joins two pieces of text and needs no keyword.
- A name with an apostrophe shows that a fix still serves real users.
- A route that takes the login parameter without using it is also found by the login recipe. Every new route must use it.

## Review Focus

1. **The student refuses quotes.** Real names contain them, so the result must be `app_broken`, with a message that does not name the route. Test in Task 3.
2. **The student refuses one keyword.** The result must be `not_fixed`. Test in Task 3.
3. **The student doubles the quotes.** This works in SQLite, so it passes, but `review` must say why parameters are safer. Test in Task 3.
4. **A medium lab now has two possible bugs.** The briefing must match the planted one, and `--recipe` must still choose. Test in Task 3.
5. **The query contains braces or a `?` inside quoted text.** `plant` would change its meaning, so such routes are skipped. Test in Task 2.

## File Structure

```text
sample_apps/{shop,clinic,school}/app/database.py        the in-memory database
sample_apps/{shop,clinic,school}/app/routers/<new>.py   three lookup routes each
sample_apps/lookups.json                                requests for each route, never copied into a lab
scripts/plab/recipes/raw_sql_query.py                   the new recipe
scripts/plab/recipes/{base,missing_login_check,missing_owner_check}.py, scripts/plab/lab.py
```

---

### Task 1: A database in the sample apps

**Files:**
- Create: `sample_apps/*/app/database.py`, one router per app, `sample_apps/lookups.json`
- Modify: `sample_apps/*/app/main.py`, `sample_apps/*/tests/test_app.py`
- Test: `tests/test_sample_apps.py`

| App | New GET routes, each with a `name` query parameter | Query style |
| --- | --- | --- |
| shop | `/wishlist/find`, `/gift-cards/find`, `/reviews/find` | one line, `WHERE owner = ? AND name = ?` |
| clinic | `/supplies/find`, `/devices/find`, `/contacts/find` | the same, in a triple-quoted string over several lines |
| school | `/clubs/find`, `/books/find`, `/trips/find` | one line, with the text parameter first: `WHERE name = ? AND student_id = ?` |

`database.py` creates `db = sqlite3.connect(":memory:", check_same_thread=False)`, sets `row_factory = sqlite3.Row`, and fills one table per route. Each table has at least three rows: a plain name and a name with an apostrophe that belong to the test user, and one that belongs to someone else. Each route returns the record, or 404 if there is none.

**Interfaces:**
- Produces `lookups.json`, keyed by app and then by route function. Values are not URL-encoded:

```json
{
  "shop": {
    "find_wish": {
      "headers": {"Authorization": "Bearer alice-token"},
      "path": "/wishlist/find",
      "plain": "Mug",
      "apostrophe": "Baker's hat"
    }
  }
}
```

- [x] **Step 1:** Write failing tests, run for each app:
  - `test_lookups_match_the_app`: for each of the 3 entries, `plain` and `apostrophe` give 200 with the headers, and `plain` gives 401 without them.
  - `test_lookup_routes_fit_no_older_recipe`: the login recipe still finds 4 candidates and the owner recipe still finds 3.
- [x] **Step 2:** Run them. Expected: fail.
- [x] **Step 3:** Add the databases, routes and `lookups.json`. In each app's own tests, check that a user finds their plain record and gets 404 for someone else's. Do not test the apostrophe there: that test would catch the bug, so the route could not be used for a lab.
- [x] **Step 4:** Run all tests. Expected: pass, including the clean scan. Commit: `add a small database to the sample apps`.

---

### Task 2: Raw-SQL recipe

**Files:**
- Create: `scripts/plab/recipes/raw_sql_query.py`
- Test: `tests/test_raw_sql_query.py`

The recipe is not added to `RECIPES` until Task 3, so every commit passes all tests.

**Values:**
- `id="raw-sql-query"`, `title="Query built from raw text"`, `level="medium"`, `needs_sample=True`, `owasp="A05:2025 Injection (CWE-89)"`
- `briefing="A tester typed some odd punctuation into a search and got a record that does not match it."`
- `open_message="The app works, but text from a visitor can still change what a search does."`
- `broken_message="The app starts, but a search for an ordinary name no longer works. Names can contain an apostrophe."`
- `real_problem="In {file}, the route function {function} seems to treat text from a visitor as part of a database query."`
- Hints:
  1. `Follow the text that a visitor types until it is used. The problem is somewhere in "{area}".`
  2. `Compare how {file} and the rest of the app hand a visitor's text to the database. One place is different.`
  3. `A database cannot tell your query from a visitor's text once they are one string. Ask how to send them separately.`
- `lesson`: the route put the visitor's text inside the query, so a quote ended the text early and the rest was run as part of the query.
- `prevention`: always pass values as parameters, for example `db.execute("... WHERE name = ?", (name,))`. Refusing or doubling quotes is easy to get wrong, and refusing them also blocks real names. Add a test with a name that contains an apostrophe.

**What counts as a match:** a GET route with exactly one call to `.execute(query, values)`, where:

- `query` is one plain string literal in double quotes or triple double quotes, without a prefix, a backslash or a brace, and with every `?` outside quoted SQL text
- `values` is a tuple with one item for each `?`
- exactly one item is the name of a route parameter annotated `str`

| Before | After |
| --- | --- |
| `db.execute("... WHERE name = ?", (name,))` | `db.execute(f"... WHERE name = '{name}'")` |
| `db.execute("... WHERE owner = ? AND name = ?", (user["name"], name))` | `db.execute(f"... WHERE owner = ? AND name = '{name}'", (user["name"],))` |

| `visits`, in order | Value of `name` |
| --- | --- |
| 1. without login | `plain` |
| 2. ordinary | `plain` |
| 3. apostrophe | `apostrophe` |
| 4. first attack | `x' OR '1'='1` |
| 5. second attack | `plain` split after its first letter: `M' \|\| 'ug` |

`visits` encodes the value with `urllib.parse.urlencode`, and returns an empty tuple when `lookups.json` has no entry.

| Rule | Meaning |
| --- | --- |
| `is_safe` | visit 1 is 401 or 403, and visits 4 and 5 are 400, 404 or 422 |
| `is_open` | visit 1, 4 or 5 is 2xx |
| `still_works` | visit 2 is 200, and visit 3 is 200 unless visit 4 or 5 is 2xx |

The exception in `still_works` is needed because the bug itself breaks names with an apostrophe. While the hole is open, `check` must say `not_fixed`, not `app_broken`.

- [x] **Step 1:** Write failing tests:

| Test name | Input | Expected |
| --- | --- | --- |
| `test_finds_sample_app_routes` | each sample app | its 3 lookup routes |
| `test_plants` | both rows of the table above, a triple-quoted query, CRLF, and a Nepali comment on the line before | exactly the expected text; every other byte is the same |
| `test_text_parameter_first` | `(name, user["id"])` | `(user["id"],)` remains |
| `test_plants_after_disguise` | each sample app after `disguise` | `plant` works for every candidate |
| `test_skips_unsafe_rewrites` | a brace, a backslash, a single-quoted or prefixed literal, `'?'` inside the SQL, a list or dict of values, `*values`, a different number of `?` | no candidate |
| `test_skips_other_routes` | an `int` parameter, two `execute` calls, POST, a query that is already an f-string | no candidate |
| `test_rules` | all five rows under "Facts already checked", and `(401, 200, 200, 500, 500)` | as in the table; the last is neither safe nor open |

- [x] **Step 2:** Run them. Expected: fail.
- [x] **Step 3:** Implement with `ast` and `byte_range`.
- [x] **Step 4:** Run the tests. Expected: all pass. Commit: `add raw SQL query recipe`.

---

### Task 3: Grade the new bug

**Files:**
- Modify: `scripts/plab/recipes/__init__.py`, `base.py`, `missing_login_check.py`, `missing_owner_check.py`, `scripts/plab/lab.py`
- Test: `tests/test_create_lab.py`, `tests/test_check.py`, `tests/test_sample_apps.py`

**Interfaces:**
- `Recipe` gets `broken_message: str`, which `_grade` uses when `still_works` is false. The owner recipe takes over the sentence that is now in `lab.py`. The login recipe has an empty one, because its `still_works` is always true.
- The `no_matching_code` message no longer says "login check": `PatchLab found no GET route with a security check that it knows how to remove.`

- [x] **Step 1:** Write failing tests:
  - `test_every_route_makes_a_valid_lab`: now 10 candidates per app, all valid.
  - `test_medium_briefing_matches_the_bug`: for both medium recipes, `start --recipe ID` returns that recipe's briefing.
  - `test_medium_can_choose_either_bug`: with `random.shuffle` replaced so that each order is tried, `--level medium` makes both kinds of lab.
  - `test_lookups_are_not_in_the_lab`: no lab file and no output of `start`, `hint` or `check` contains `lookups.json` or a lookup address.
  - For a raw-SQL lab: `test_parameters_pass`, `test_unchanged_query_is_not_fixed`, `test_refusing_a_keyword_is_not_fixed`, `test_refusing_quotes_is_app_broken`, `test_doubled_quotes_pass`, `test_review_explains_parameters`.
- [x] **Step 2:** Run them. Expected: fail.
- [x] **Step 3:** Implement. In existing tests that need the owner bug, replace `level="medium"` with `recipe_id="missing-owner-check"`, because the level no longer decides the bug.
- [x] **Step 4:** Run all tests and `claude plugin validate . --strict`. Expected: pass. Commit: `add raw SQL labs`.

---

### Task 4: Release 0.3.0

**Files:**
- Modify: `.claude-plugin/plugin.json`, `README.md`, `DESIGN.md`

- [x] **Step 1:** In Claude Code, with `claude --plugin-dir .`, complete one raw-SQL lab: start, three hints, a fix that refuses quotes, a fix that refuses a keyword, a correct fix, review.
- [x] **Step 2:** Update the README: the bug table, 30 labs instead of 21, how this bug is tested, and the limits below. Update the bug catalogue and Known limits in `DESIGN.md`. Set the version to `0.3.0`.
- [x] **Step 3:** Run all tests on Python 3.10 and 3.13, push, and confirm that GitHub Actions passes on Windows and Ubuntu. Commit: `release 0.3.0`.

## Known limits of this plan

- `check` tries two attacks. A filter written to stop exactly these two, and to allow apostrophes, would pass.
- `--level medium` chooses between two bugs at random. Only `--recipe` chooses the bug.
- `/patchlab:scan` does not look for raw SQL.

## Not in this plan

The other three bugs, other databases, SQLAlchemy, raw-SQL labs in the user's own projects, and testing with students.
