# PatchLab plugin design

Dec 23, 2026 · @Ai Bot

PatchLab is a Claude plugin that plants one realistic security bug in a private copy of a sample app or your own project, then coaches you to find it, fix it and prove the fix with tests.

## Goals and limits

Security scanners find problems for you. PatchLab trains you to find them yourself, in small apps that look like real ones.

**Who it helps**

- Developers who want to spot security mistakes during code review.
- Cybersecurity students who need realistic defensive practice.

**Version 1 will**

- Support Python web projects, with FastAPI first.
- Include three sample apps (shop, clinic and school) as the main way to practice.
- Accept your own project when it fits. In the [trial](TRIAL.md), 0 of 3 real projects did.
- Plant one bug per lab and grade the fix with tests.

**Version 1 will not**

- Attack live systems or write attack tools.
- Replace a security scanner or a professional audit.
- Include team scoreboards, a website or incident-response labs.

PatchLab fails if it changes the real project, gives away the answer, or marks a broken fix as correct.

## How a lab works

Claude Code puts the plugin name before each command, so `/lab start` becomes `/patchlab:start`.

1. **`/patchlab:start`** copies a sample app, plants a bug and shows a short briefing. You can name the app, or give the folder of your own project. You can also choose easy, medium or hard. Without a level, the lab is easy.
2. **You investigate** the copy and edit the code yourself.
3. **`/patchlab:hint`** gives one hint at a time: first the area, then the file, then the idea behind the bug. It never shows the fix.
4. **`/patchlab:check`** runs the tests and says whether the hole is closed and the app still works.
5. **`/patchlab:review`** explains the bug, its OWASP category, your fix and how to prevent it. Before you pass, it asks whether you want to give up and see the answer.

A briefing looks like this:

```
Lab 3 · Medium · Orders API
Report: "A customer says they saw someone else's order."
Your job: find the cause and fix it without breaking the app.
Folder: ~/.patchlab/labs/lab-3
```

**Scan your own code:** `/patchlab:scan` is separate from the labs. It reads a FastAPI project you own or may check, and lists routes that may be missing a login check. It never runs or changes the project, and you decide whether to fix anything.

## Approaches

The recommended build is **B: skills and a local script with fixed bug recipes**. It keeps the answer out of the student’s chat and needs no server.

| Approach | Strength | Weakness |
| --- | --- | --- |
| A. Skills only | Fastest to build | The planted bug can appear in the chat, and copying is less predictable |
| B. Skills + script with fixed recipes (recommended) | Reliable copying and grading, with the answer hidden | Each recipe fits only the code patterns it recognizes |
| C. Hosted lab server | Allows scoreboards and shared labs | Costs money, and users must upload their code |

## Bug catalogue

Each lab removes or weakens a protection that already exists in the code. PatchLab picks only bugs that fit the project.

| Level | Bug | What the student learns |
| --- | --- | --- |
| Easy | Error messages reveal internal details (0.4.0) | Safe error handling |
| Easy | A login check is missing on one route (0.1.0) | Authentication on every route |
| Medium | A user can open another user’s record (0.2.0) | Ownership checks |
| Medium | A database query is built from raw text (0.3.0) | Parameterized queries |
| Hard | A user can set a field such as `role` (0.5.0) | Allowlisting input fields |
| Hard | An expired login token is still accepted (0.6.0) | Token validation |

## Parts and safety rules

| Part | Job |
| --- | --- |
| Five skills | Run start, hint, check, review and scan |
| Answer guard | A hook that stops Claude from opening answer files |
| Python script | Copies the project, plants the bug, adds harmless edits, saves lab state and runs tests |
| Bug catalogue | One recipe file per bug: how to find a match, plant it, give hints and explain it |
| Three sample apps | Provide labs that always work, each with a different login style |

**Safety rules**

- The script compares file fingerprints before and after planting, to confirm the original project is unchanged.
- The copy leaves out `.env` files, keys, databases, git history and installed packages.
- Tests use dummy settings and a temporary local database.
- Every lab carries a clear “contains a deliberate bug, do not deploy” notice.
- The script needs no server. Claude still reads the project code through the user’s normal Claude session.
- The answer sits in a separate file that a hook stops Claude from opening. A determined student could still find it.

**When something goes wrong**

- **The project does not run:** explain why and offer a sample app.
- **No bug fits:** say so and offer a sample app.
- **The original already has the weakness:** stop, tell the user privately in the chat and offer to help fix it.
- **Planting fails:** try up to five matching places, then delete only the new lab copy and explain why.

## Testing and release

A lab is valid only when its security test passes on the original code, fails after planting and passes again after a correct fix. The app’s normal tests must pass at all three points.

**Version 1 is ready when**

- [ ] Each of the six bugs works in at least one sample app.
- [ ] Every sample app offers at least four different places for the login bug.
- [ ] The scan recognizes the login styles that the trial found in a real project.
- [ ] The original project is unchanged after every test run.
- [ ] Hints and check results never show the answer.
- [ ] A deliberately wrong fix is rejected.
- [ ] Three students finish a lab without help from the author.

**Release order**

1. Build the sample app and one easy lab.
2. Try that lab on three real FastAPI projects. Done: 0 of 3 fit, so sample apps come first.
3. Add the clinic and school apps.
4. Finish the commands and release 0.1.0 with one bug, then add the other five. Done: 0.2.0 adds the missing owner check, 0.3.0 adds the raw SQL query, 0.4.0 adds the leaking error message, 0.5.0 adds the unprotected field, and 0.6.0 adds the expired login.
5. Test with students, fix problems and submit it to the plugin directory.

## Known limits

- Version 0.6.0 has six bug types, in GET routes, PATCH routes and login functions of FastAPI projects.
- Labs in someone’s own project always use the missing login check. The other bugs use only the sample apps, because PatchLab cannot know the users and records in someone’s own project.
- Leaking error labs are graded with a fixed list of words. A leak in other words would pass.
- A fix for an unprotected field passes if it lists every forbidden field, although a list of allowed fields is safer.
- Raw SQL labs are graded with two attacks. A filter written to stop exactly these two would pass.
- A project needs a working Python environment. The sample apps do not need one of yours, because PatchLab sets it up once.
- The sample apps are public, so a student could compare a lab with the original. Harmless edits make this harder, not impossible.
- Tests can misjudge an unusual fix. Projects without their own tests get “needs review” instead of an automatic pass.
- Claude may read some project code, so confidential projects should not be used.
- Fixing the planted bug does not prove that the real project is secure. The scan finds only possible missing login checks, so an empty result does not prove it either.

SOC Simulator, with fake incidents and generated logs, is a candidate for version 2.
