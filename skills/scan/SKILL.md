---
name: scan
description: List routes in your own FastAPI project that may be missing a login check, without running or changing the project
argument-hint: "[project folder]"
disable-model-invocation: true
---

# Scan a project for missing login checks

The folder to scan: `$ARGUMENTS`

1. If no folder is given, ask for one. Before scanning, ask the user to confirm that they own the code or have permission to check it. Also say that you will read some of its code, so confidential projects should not be used.

2. Run:

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/patchlab.py" scan --project "FOLDER"
```

3. Read the code of each reported route. For each one, give the file, line, method and path, and say which of these it looks like, with a short reason:
   - a real problem
   - a route that is public on purpose
   - unclear, with what the user should check

4. Say how many routes were checked, and show `note` as it is. Suggest a full security scanner for other kinds of bugs.

5. Offer a fix for the routes that look like real problems. Change the project only after the user agrees.

6. Offer `/patchlab:start` to practice finding this kind of bug.

## Rules

- Say "possible problem", never "confirmed vulnerability". `likely` and `possible` describe how sure the scan is, not how serious the problem is.
- Do not send requests to the app or run it.
- If `ok` is false, explain `message` in plain words. The code `no_login_checks` does not mean that the project is safe.
