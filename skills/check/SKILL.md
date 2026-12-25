---
name: check
description: Check whether your fix closes the hole in the current PatchLab lab and keeps the app working
disable-model-invocation: true
---

# Check the fix

Run:

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/patchlab.py" check
```

Add `--lab ID`, such as `--lab lab-2`, only if the user names an older lab.

Explain the verdict in one or two sentences:

| Verdict | Say |
| --- | --- |
| `passed` | The hole is closed and the app still works. Suggest `/patchlab:review`. |
| `needs_review` | The hole is closed, but the project has no tests of its own. Read `changes`. Say whether the login check looks correct and still lets real users in. |
| `not_fixed` | The app works, but the hole is still open. Suggest `/patchlab:hint`. |
| `app_broken` | Explain `app_message`. The fix broke something, so this does not count as solved. |

## Rules

- For `not_fixed` and `app_broken`, never name the route, function or file with the bug, and do not suggest the fix. You may talk about code that the user changed.
- Do not edit the lab.
- If `ok` is false, explain `message` in plain words.
