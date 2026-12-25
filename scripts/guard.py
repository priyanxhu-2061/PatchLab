"""Hook that keeps Claude from opening PatchLab's answer files by accident.

It reads a PreToolUse event from stdin, and prints a denial or nothing. It is not a security
boundary: a determined student can still open the files.
"""

import json
import os
import posixpath
import re
import sys
from pathlib import Path

DENIAL = {
    "hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": "PatchLab answers stay hidden during a lab. Use "
        "/patchlab:hint, or /patchlab:review to finish.",
    }
}
HOME_NAMES = re.compile(r"\$\{?home\}?|\$env:userprofile|%userprofile%|~(?=/|$|[\s\"';&|])")


def normalize(text: str) -> str:
    """One spelling for every path: lower case, forward slashes, and the full home folder."""
    user_home = Path.home().as_posix().lower()
    return HOME_NAMES.sub(lambda _: user_home, text.replace("\\", "/").lower())


def patchlab_home() -> str:
    folder = os.environ.get("PATCHLAB_HOME") or Path.home() / ".patchlab"
    return str(Path(folder).absolute())


def path_is_protected(path: str, cwd: str, home: str) -> bool:
    """Whether a path is the PatchLab folder itself, or is inside the answers folder."""
    full = posixpath.normpath(posixpath.join(normalize(cwd), normalize(path)))
    # Also follow links. This needs the original spelling, because case can matter on disk.
    real = normalize(os.path.realpath(os.path.join(cwd, os.path.expanduser(path))))
    real_home = normalize(os.path.realpath(home))
    return any(
        p == h or (p + "/").startswith(h + "/answers/")
        for p, h in ((full, normalize(home)), (real, real_home))
    )


def text_is_protected(text: str, cwd: str, home: str) -> bool:
    """Whether a command or a file pattern mentions the answers, or the folder around them."""
    text, cwd, home = normalize(text), normalize(cwd), normalize(home)
    # Paths that stay inside a lab, the state files or the sample environment are fine.
    allowed = re.escape(home) + r"/(?:labs/(?!\.\.)[^/\s\"';&|]+|state|venv)(?:/(?!\.\.)[^/\s\"';&|]*)*(?!/)"
    text = re.sub(allowed, "", text)
    if re.search(re.escape(home) + r"(?![\w.-])", text) or re.search(r"\.\./answers\b", text):
        return True
    in_home = cwd == home or cwd.startswith(home + "/answers")
    return in_home and "answer" in text


def is_protected(event: dict) -> bool:
    tool, given = event["tool_name"], event["tool_input"]
    home = patchlab_home()
    cwd = event.get("cwd") or os.getcwd()
    if tool in ("Bash", "PowerShell"):
        return text_is_protected(given["command"], cwd, home)
    if tool == "Read":
        return path_is_protected(given["file_path"], cwd, home)
    folder = given.get("path") or cwd
    if path_is_protected(folder, cwd, home):
        return True
    return tool == "Glob" and text_is_protected(given["pattern"], cwd, home)


def main() -> None:
    try:
        event = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        protected = is_protected(event)
    except Exception:
        return  # a broken hook must never block normal work
    if protected:
        print(json.dumps(DENIAL))


if __name__ == "__main__":
    main()
