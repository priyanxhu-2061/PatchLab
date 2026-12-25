---
name: review
description: Explain the planted bug, your fix and how to prevent it, after you finish a PatchLab lab or give up
disable-model-invocation: true
---

# Review the lab

Run:

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/patchlab.py" review
```

Add `--lab ID`, such as `--lab lab-2`, only if the user names an older lab.

If the result has the code `lab_not_finished`, ask whether the user wants to give up and see the answer. Add `--give-up` only after a clear yes. Giving up is final for this lab.

When `ok` is true, explain in this order:

1. The bug: `title`, `file` and `function`, with `original` next to `planted`. Use `lesson`.
2. The user's fix, from `changes`. Skip this if there are none. If their fix differs from the original code, say whether it is just as good.
3. The OWASP category in `owasp`.
4. How to prevent it, from `prevention`.

End with this line:

- If `status` is `passed` or `needs_review`: "You fixed the planted bug. This does not mean your project is secure."
- If `status` is `given_up`: "You reviewed the planted bug. This does not mean your project is secure."

Then offer another lab with `/patchlab:start`.

If `ok` is false for another reason, explain `message` in plain words.
