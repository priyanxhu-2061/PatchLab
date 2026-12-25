# Try PatchLab: guide for testers

Thank you for helping. PatchLab gives you a small web app with one security bug, and you find and fix it. We are testing the plugin, not you. If something is confusing, that is what we want to know.

Set aside 45 minutes. Stop when the time is up, even if you are not finished.

## Before you start

You need [Claude Code](https://code.claude.com/docs) with your own account, a code editor, and Python 3.10 or newer. You should have written a little Python. You do not need to know about security.

In a terminal, run:

```bash
python --version
```

If it shows 3.10 or higher, go to the next part. If the command is not found, which is common on a Mac, try `python3 --version`. If that shows 3.10 or higher, run these two lines, and start `claude` from the same terminal window:

```bash
python3 -m venv ~/patchlab-python
```

```bash
source ~/patchlab-python/bin/activate
```

## Install

Start Claude Code by typing `claude` in the terminal. Then enter these one at a time:

```text
/plugin marketplace add priyanxhu-2061/PatchLab
/plugin install patchlab@patchlab-marketplace
```

If the `/patchlab` commands do not appear, close Claude Code and start it again.

## Do the lab

1. Note the time, then enter `/patchlab:start shop`. The first time, it asks to download a few Python packages. Say yes.
2. Open the folder it shows in your editor. Read the report, find the cause, and fix the code yourself.
3. If you are stuck, enter `/patchlab:hint`. There are three hints, and using them is fine.
4. When you think you have fixed it, enter `/patchlab:check`. You can check as often as you like.
5. After you pass, enter `/patchlab:review`. If you run out of time, you can enter it too, and choose to give up.
6. Note the time again.

Three rules make the test fair:

- Do not ask Claude to find or fix the bug.
- Do not open other pages of the PatchLab repository until you finish. Some of them name the bug.
- Do not ask the person who invited you for help. If you cannot continue, stop and write down where.

## Afterwards

Fill in the [feedback form](feedback.md) right away and send it to the person who invited you. Please leave out your name and anything private.

To remove PatchLab, enter `/plugin uninstall patchlab@patchlab-marketplace` in Claude Code. Then delete the folder `.patchlab` in your home folder, and `patchlab-python` if you made it.
