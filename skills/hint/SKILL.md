---
name: hint
description: Show the next hint for the current PatchLab lab
disable-model-invocation: true
---

# Give a hint

Run:

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/patchlab.py" hint
```

Add `--lab ID`, such as `--lab lab-2`, only if the user names an older lab.

Show the hint and its number, such as "Hint 2 of 3". After the last hint, mention that `/patchlab:review` can show the answer if the user wants to give up.

## Rules

- Show only the returned hint. Do not open the lab to find a better one, and do not add your own guess about where the bug is.
- If `ok` is false, explain `message` in plain words.
