"""Send a few requests to one route of a FastAPI app, and report the status codes.

This file runs with the target project's own Python, so it must not import PatchLab.
It reads JSON from stdin and prints one JSON object after a PATCHLAB_RESULT line. Requests go
to an in-process test client, never to a network address.
"""

import importlib
import importlib.util
import json
import re
import sys
from pathlib import Path

METHODS = {"get", "post", "put", "patch", "delete", "head", "options", "trace"}


class ProbeError(Exception):
    pass


def is_inside(path, root):
    return Path(path).resolve().is_relative_to(Path(root).resolve())


def load_app(root, module, attribute, file):
    loaded = importlib.import_module(module)
    files = {f for m in list(sys.modules.values()) if (f := getattr(m, "__file__", None))}
    # The route's own file must come from the copy too, not only the file with the app.
    elsewhere = [f for f in files if Path(f).as_posix().endswith("/" + file)]
    if not is_inside(loaded.__file__, root) or (
        elsewhere and not any(is_inside(f, root) for f in elsewhere)
    ):
        raise ProbeError(
            "wrong_project_loaded",
            "Python loaded your original project instead of the lab copy. This happens when the "
            "project is installed in its own environment, for example with pip install -e. "
            "PatchLab stopped so that your original code is not used.",
        )
    return getattr(loaded, attribute)


def probe(request):
    if not any(importlib.util.find_spec(name) for name in ("httpx", "httpx2")):
        raise ProbeError(
            "missing_test_client",
            "FastAPI's test client needs the httpx package. Install httpx in the project's "
            "Python environment, then try again.",
        )
    app = load_app(request["root"], request["module"], request["attribute"], request["file"])
    from fastapi.testclient import TestClient

    routes = [
        (method, path)
        for path, item in app.openapi()["paths"].items()
        for method in item if method in METHODS
    ]
    # Included routers have no path in app.routes, so match FastAPI's default operation ID.
    # A known path is better: it still works after the student renames the function.
    matches = [
        path for method, path in routes
        if method == request["method"] and (
            path == request["path"] if request["path"]
            else app.openapi()["paths"][path][method].get("operationId")
            == re.sub(r"\W", "_", request["function"] + path) + "_" + method
        )
    ]
    replies = [(0, False) for _ in request["visits"]]
    # The bug can be outside a route, in a login function. Then every visit has its own URL.
    if len(matches) == 1 or all(visit["url"] for visit in request["visits"]):
        url = re.sub(r"\{[^}]*\}", "1", matches[0]) if len(matches) == 1 else ""
        # Not used as a context manager, so the app's startup code does not run.
        client = TestClient(app, raise_server_exceptions=False, follow_redirects=False)
        replies = []
        for visit in request["visits"]:
            answer = client.request(
                (visit["method"] or request["method"]).upper(), visit["url"] or url,
                headers=visit["headers"], json=visit["body"],
            )
            text = f"{answer.text} {answer.headers}".lower()
            found = any(word.lower() in text for word in visit["words"])
            replies.append((answer.status_code, found))
    return {
        "replies": replies, "routes": routes,
        "path": matches[0] if len(matches) == 1 else "",
    }


def main():
    request = json.load(sys.stdin)
    sys.path.pop(0)  # PatchLab's scripts folder must not hide the project's modules
    try:
        result = probe(request)
    except ProbeError as error:
        result = {"code": error.args[0], "message": error.args[1]}
    except BaseException as error:  # includes SystemExit raised by the project
        result = {
            "code": "app_does_not_start",
            "message": f"The app could not start: {type(error).__name__}: {error}",
        }
    print("\nPATCHLAB_RESULT\n" + json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
