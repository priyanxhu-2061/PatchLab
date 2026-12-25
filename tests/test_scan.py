import pytest
from test_create_lab import command

from plab.errors import LabError
from plab.lab import SAMPLE_APPS
from plab.scan import scan_project
from plab.workspace import fingerprint

LOGIN = """\
from typing import Annotated
from fastapi import APIRouter, Depends, FastAPI, HTTPException
def user():
    raise HTTPException(status_code=401)
"""
OPEN = "@r.delete('/items/{id}')\ndef remove(id: int):\n    return id\n"
ONE = "@r.get('/a', dependencies=[Depends(user)])\ndef a():\n    return 1\n"
TWO = "@r.get('/b')\ndef b(u: str = Depends(user)):\n    return u\n"
INCLUDED = "app = FastAPI()\napp.include_router(r)\n"


def write(root, files):
    for name, code in files.items():
        file = root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(code, encoding="utf-8")
    return root


def scan(tmp_path, code, **files):
    files = {f"{name}.py": text for name, text in files.items()}
    return scan_project(write(tmp_path / "project", {"main.py": LOGIN + code, **files}))


@pytest.mark.parametrize("name", SAMPLE_APPS)
def test_clean_sample_apps(name):
    assert scan_project(SAMPLE_APPS[name]) == []


def test_finds_open_route_among_protected_ones(tmp_path):
    [finding] = scan(tmp_path, "r = APIRouter()\n" + ONE + TWO + OPEN + INCLUDED)
    assert (finding.file, finding.function, finding.method) == ("main.py", "remove", "delete")
    assert (finding.path, finding.confidence) == ("/items/{id}", "likely")
    assert finding.line == len((LOGIN + "r = APIRouter()\n" + ONE + TWO).splitlines()) + 2
    assert finding.reason


def test_few_protected_neighbours_is_only_possible(tmp_path):
    more = OPEN.replace("remove", "other").replace("/items", "/others")
    found = scan(tmp_path, "r = APIRouter()\n" + ONE + OPEN + more + INCLUDED)
    # One of the two other routes is protected for each finding: exactly half.
    assert [f.confidence for f in found] == ["likely", "likely"]
    third = OPEN.replace("remove", "third").replace("/items", "/third")
    found = scan(tmp_path, "r = APIRouter()\n" + ONE + OPEN + more + third + INCLUDED)
    assert [f.confidence for f in found] == ["possible"] * 3


def test_single_open_route_is_only_possible(tmp_path):
    assert [f.confidence for f in scan(tmp_path, "r = APIRouter()\n" + OPEN + INCLUDED)] == ["possible"]


def test_used_login_parameter_counts(tmp_path):
    assert scan(tmp_path, "r = APIRouter()\n" + TWO + INCLUDED) == []


def test_router_protection_counts(tmp_path):
    assert scan(tmp_path, "r = APIRouter(dependencies=[Depends(user)])\n" + OPEN + INCLUDED) == []


@pytest.mark.parametrize("imports,target", [
    ("from app.routers import reports", "reports.router"),
    ("from app.routers.reports import router", "router"),
    ("from app.routers.reports import router as r2", "r2"),
    ("from .routers import reports", "reports.router"),
    ("import app.routers.reports", "app.routers.reports.router"),
    ("import app.routers.reports as rep", "rep.router"),
    ("from app.routers import reports_router", "reports_router"),
])
@pytest.mark.parametrize("dependencies", ["", ", dependencies=[Depends(user)]"])
def test_include_router_protection_counts(tmp_path, imports, target, dependencies):
    root = write(tmp_path / "project", {
        "app/__init__.py": "",
        "app/auth.py": LOGIN,
        "app/routers/__init__.py": "from .reports import router as reports_router\n",
        "app/routers/reports.py": (
            "from fastapi import APIRouter\nrouter = APIRouter()\n"
            + ONE.replace("@r", "@router") + OPEN.replace("@r", "@router")
        ),
        "app/main.py": (
            "from fastapi import Depends, FastAPI\nfrom app.auth import user\n"
            f"{imports}\napp = FastAPI()\napp.include_router({target}{dependencies})\n"
        ),
    })
    found = scan_project(root)
    # Without the dependency the inclusion must still be understood, which gives "likely".
    assert [f.confidence for f in found] == ([] if dependencies else ["likely"])


def test_nested_include_protection_counts(tmp_path):
    outer = "outer = APIRouter()\nouter.include_router(r)\napp = FastAPI()\n"
    closed = "app.include_router(outer, dependencies=[Depends(user)])\n"
    assert scan(tmp_path, "r = APIRouter()\n" + OPEN + outer + closed) == []
    # A second, open inclusion makes the same route reachable without a login.
    both = closed + "app.include_router(outer, prefix='/v2')\n"
    assert len(scan(tmp_path, "r = APIRouter()\n" + OPEN + outer + both)) == 1


def test_app_protection_counts(tmp_path):
    code = "app = FastAPI(dependencies=[Depends(user)])\n" + OPEN.replace("@r", "@app")
    assert scan(tmp_path, code) == []
    router = "r = APIRouter()\n" + OPEN + "app = FastAPI(dependencies=[Depends(user)])\n"
    assert scan(tmp_path, router + "app.include_router(r)\n") == []


def test_public_routes_are_ignored(tmp_path):
    code = "app = FastAPI()\n" + "".join(
        f"@app.post({path!r})\ndef f{i}():\n    return 1\n"
        for i, path in enumerate(["/login", "/register", "/token", "/health", "/", "/auth/refresh/"])
    )
    assert scan(tmp_path, code) == []


def test_empty_path_on_a_router_is_not_public(tmp_path):
    code = "r = APIRouter(prefix='/orders')\n@r.get('')\ndef orders():\n    return 1\n"
    assert [f.function for f in scan(tmp_path, code + INCLUDED)] == ["orders"]
    code = "r = APIRouter(prefix='/login')\n@r.post('')\ndef login():\n    return 1\n"
    assert scan(tmp_path, code + INCLUDED) == []


def test_middleware_lowers_confidence(tmp_path):
    code = "r = APIRouter()\n" + ONE + OPEN + INCLUDED
    custom = "@app.middleware('http')\nasync def m(request, call_next):\n    return await call_next(request)\n"
    [finding] = scan(tmp_path, code + custom)
    assert finding.confidence == "possible" and "middleware" in finding.reason
    [finding] = scan(tmp_path, code + "app.add_middleware(LoginMiddleware)\n")
    assert finding.confidence == "possible"
    # Common middleware that never checks a login does not count.
    [finding] = scan(tmp_path, code + "app.add_middleware(CORSMiddleware, allow_origins=[])\n")
    assert finding.confidence == "likely"


def test_unresolved_router_lowers_confidence(tmp_path):
    code = "r = APIRouter()\n" + ONE + OPEN + "app = FastAPI()\nfor x in [r]:\n    app.include_router(x)\n"
    [finding] = scan(tmp_path, code)
    assert finding.confidence == "possible" and "router" in finding.reason


def test_type_alias_counts(tmp_path):
    root = write(tmp_path / "project", {
        "auth.py": LOGIN + "SignedIn = Annotated[str, Depends(user)]\n",
        "main.py": (
            "from fastapi import FastAPI\nfrom auth import SignedIn\napp = FastAPI()\n"
            "@app.get('/me')\ndef me(who: SignedIn):\n    return who\n"
        ),
    })
    assert scan_project(root) == []


@pytest.mark.parametrize("error,raised", [
    ("class ApiError(Exception):\n    pass\n", "ApiError(401, 'NO')"),
    ("class ApiError(HTTPException):\n    pass\n", "ApiError(status=403)"),
    (
        "class NoLogin(HTTPException):\n    def __init__(self):\n        super().__init__(401)\n",
        "NoLogin()",
    ),
])
def test_own_error_class_counts(tmp_path, error, raised):
    check = f"{error}def own():\n    raise {raised}\n"
    route = "app = FastAPI()\n@app.get('/a')\ndef a(u: str = Depends(own)):\n    return u\n"
    assert scan(tmp_path, check + route) == []


@pytest.mark.parametrize("check", [
    "def require_role(role):\n    def check(u: str = Depends(user)):\n        return u\n    return check\n",
    "class require_role:\n    def __init__(self, role):\n        self.role = role\n"
    "    def __call__(self, u: str = Depends(user)):\n        return u\n",
])
@pytest.mark.parametrize("use", ["require_role('ADMIN')", "admin"])
def test_check_factory_counts(tmp_path, check, use):
    route = f"app = FastAPI()\n@app.get('/a', dependencies=[Depends({use})])\ndef a():\n    return 1\n"
    assert scan(tmp_path, check + "admin = require_role('ADMIN')\n" + route) == []


def test_check_inside_the_route_counts(tmp_path):
    code = "app = FastAPI()\n@app.get('/a')\ndef a(request):\n    {}\n    return 1\n"
    assert scan(tmp_path, code.format("user(request)")) == []
    assert scan(tmp_path, code.format("raise HTTPException(403)")) == []
    assert len(scan(tmp_path, code.format("raise HTTPException(404)"))) == 1


def test_app_factory_is_scanned(tmp_path):
    code = "def create_app():\n    app = FastAPI()\n    app.include_router(r)\n    return app\n"
    [finding] = scan(tmp_path, "r = APIRouter()\n" + ONE + OPEN + code)
    assert finding.confidence == "likely"


def test_no_login_anywhere(tmp_path):
    root = write(tmp_path / "project", {"main.py": "from fastapi import FastAPI\napp = FastAPI()\n"})
    with pytest.raises(LabError) as e:
        scan_project(root)
    assert e.value.code == "no_login_checks"


def test_findings_are_sorted(tmp_path):
    helper = LOGIN + "app2 = FastAPI()\n" + OPEN.replace("@r", "@app2")
    found = scan(tmp_path, "r = APIRouter()\n" + ONE + OPEN + INCLUDED, aaa=helper)
    assert [(f.confidence, f.file) for f in found] == [("likely", "main.py"), ("possible", "aaa.py")]


def test_scan_never_runs_project(tmp_path):
    marker = tmp_path / "ran.txt"
    code = f"open({str(marker)!r}, 'w').close()\nr = APIRouter()\n" + OPEN + INCLUDED
    root = write(tmp_path / "project", {"main.py": LOGIN + code})
    before = fingerprint(root)
    code, output = command("scan", "--project", root)
    assert code == 0 and set(output) == {"ok", "routes_checked", "findings", "note"}
    assert output["routes_checked"] == 1
    assert set(output["findings"][0]) == {
        "file", "line", "function", "method", "path", "confidence", "reason",
    }
    assert output["note"] == (
        "This checks only for missing login checks. No findings does not mean the project is secure."
    )
    assert not marker.exists()
    assert fingerprint(root) == before


def test_scan_refuses_lab_copy(home):
    folder = write(home / "labs/lab-1", {"main.py": LOGIN})
    for root in [folder, home / "labs", home]:
        with pytest.raises(LabError) as e:
            scan_project(root)
        assert e.value.code in ("lab_copy", "project_contains_labs")
    with pytest.raises(LabError) as e:
        scan_project(folder)
    assert e.value.code == "lab_copy"


def test_missing_folder(tmp_path):
    with pytest.raises(LabError) as e:
        scan_project(tmp_path / "nothing")
    assert e.value.code == "project_not_found"
