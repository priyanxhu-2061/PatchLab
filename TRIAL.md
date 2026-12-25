# Project trial

Run on 2026-12-25 with Python 3.12 on Linux, using fresh clones of three FastAPI projects by the
plugin's author. No file tracked by git changed in any project.

| Project | Matching routes | Valid labs | Error |
| --- | --- | --- | --- |
| A: small to-do API | 0 | 0 | `no_matching_code` |
| B: larger API with roles | 0 | 0 | `no_matching_code` |
| C: recommendation API | 0 | 0 | `no_matching_code` |

**Result: 0 of 3 projects can be used for a lab.**

## Why

- **A** has no login at all, so there is nothing to remove.
- **B** has logins on nearly every route, but in a style the recipe does not recognize:
  - The login check is a shared type alias, `Alias = Annotated[User, Depends(check)]`.
  - It raises the project's own error class instead of `HTTPException`.
  - The app is made by a factory function, so there is no `app = FastAPI()` line.
  - Most routes use the logged-in user in their code. Only one GET route does not.
  - Its tests need a running PostgreSQL server, which PatchLab does not provide.
- **C** has one route that asks for a login check, but no file defines that check yet. The app that
  runs does not include that route.

## What this means

By the plan's decision table, 0 of 3 means: use several realistic sample apps instead of the
user's own projects, after approval.
