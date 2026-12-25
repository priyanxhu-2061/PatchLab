# PatchLab

A Claude Code plugin that plants one realistic security bug in a private copy of
your FastAPI project, then coaches you to find it, fix it and prove the fix with tests.

**Status: in development.** The lab engine works from the command line. The
`/patchlab:*` commands come after the project trial described in [PLAN.md](PLAN.md).
See [DESIGN.md](DESIGN.md) for the design.

## Development

```bash
python -m venv .venv
.venv/bin/python -m pip install -r sample_app/requirements.txt pytest-xdist
.venv/bin/python -m pytest -n auto
```

On Windows, use `.venv\Scripts\python` instead of `.venv/bin/python`.

License: MIT
