---
name: start
description: Start a PatchLab lab, a private copy of a sample app or your own FastAPI project with one planted security bug to find and fix
argument-hint: "[shop, clinic, school or project folder] [easy, medium or hard]"
disable-model-invocation: true
---

# Start a lab

The user asked for: `$ARGUMENTS`

1. Choose what to copy:
   - Nothing given, or `sample`: use `--sample`. PatchLab picks an app. Mention that the user can also give the folder of their own FastAPI project.
   - `shop`, `clinic` or `school`: use `--sample NAME`.
   - A folder: use `--project "FOLDER"`. First tell the user that PatchLab runs the project's code and tests on this computer, that you may read its code, and that confidential projects and projects that can reach a live database should not be used. Continue only if they agree.

   If the user gave a level, add `--level easy`, `--level medium` or `--level hard`. Otherwise PatchLab uses easy. Medium and hard work only with the sample apps.

2. Run one command:

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/patchlab.py" start --sample
```

3. If the result has the code `sample_setup_needed`, tell the user that the setup downloads FastAPI, httpx and pytest into PatchLab's own folder. Add `--setup` only after they agree.

4. When `ok` is true, show the lab number, level, app, briefing and folder, like this:

```text
Lab 3 · Easy · clinic
Report: "A tester says they could read private information without logging in."
Your job: find the cause and fix it without breaking the app.
Folder: /home/you/.patchlab/labs/lab-3
```

Use `level` and `briefing` from the result, not from this example. Then say that the lab contains a deliberate bug and must not be deployed, and that `/patchlab:hint` gives a hint and `/patchlab:check` grades the fix. If `disguised` is false, add that comparing the files with the original would show the bug.

## Rules

- Do not look for the bug, name it or fix it. Do not compare the lab with the original app. The user learns by finding it.
- If `ok` is false, explain `message` in plain words. When the user's project cannot be used, offer a sample app.
- If the code is `original_unprotected`, no bug was planted. This is a real weakness in the user's own project. Explain it, and offer to help fix the original.
