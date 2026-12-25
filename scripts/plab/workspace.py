"""Copy a project without its secrets, and check that the original stays unchanged."""

import ast
import hashlib
import os
import re
import shutil
from collections.abc import Iterator
from fnmatch import fnmatchcase
from pathlib import Path

from plab.errors import LabError

EXCLUDED_FOLDERS = {
    ".git", ".venv", "venv", "env", "node_modules", "__pycache__", ".pytest_cache",
    ".mypy_cache", "dist", "build", ".idea", ".vscode", ".claude",
}
EXCLUDED_FILES = (
    ".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx", "id_rsa*", "id_ed25519*",
    "*.db", "*.sqlite", "*.sqlite3", "*.log",
)
KEPT_FILES = {".env.example"}
TEST_FOLDERS = {"test", "tests"}
MAX_FILE_SIZE = 5 * 1024 * 1024

SCANNED_SUFFIXES = {".py", ".toml", ".ini", ".yaml", ".yml"}
DATABASE_URL = re.compile(
    r"\b(?:postgresql|postgres|mysql|mariadb|mongodb|rediss|redis)(?:\+\w+)?://([^\s\"'`<>]+)",
    re.IGNORECASE,
)


def _is_link(path: str) -> bool:
    # Windows junctions behave like links but are not symlinks (Python 3.12+ can tell).
    return os.path.islink(path) or getattr(os.path, "isjunction", lambda _: False)(path)


def _is_excluded_file(name: str) -> bool:
    name = name.lower()
    return name not in KEPT_FILES and any(fnmatchcase(name, p) for p in EXCLUDED_FILES)


def _walk(root: Path) -> Iterator[tuple[Path, list[Path]]]:
    """Yield each included folder with its included files, in a stable order."""
    for folder, folders, names in os.walk(root):
        folders[:] = sorted(
            f for f in folders
            if f.lower() not in EXCLUDED_FOLDERS and not _is_link(os.path.join(folder, f))
        )
        files = [Path(folder, n) for n in sorted(names) if not _is_excluded_file(n)]
        yield Path(folder), [
            f for f in files
            if not _is_link(str(f)) and f.is_file() and f.stat().st_size <= MAX_FILE_SIZE
        ]


def project_files(root: Path) -> list[Path]:
    return [file for _, files in _walk(root) for file in files]


def is_test_file(path: Path) -> bool:
    """Whether pytest collects this file by default."""
    return path.suffix == ".py" and (
        path.name.startswith("test_") or path.name.endswith("_test.py")
    )


def parse_project(root: Path) -> Iterator[tuple[str, ast.Module]]:
    """Parse every UTF-8 Python file that is not a test. Skip files with syntax errors."""
    for file in project_files(root):
        path = file.relative_to(root)
        if (
            file.suffix != ".py" or file.name == "conftest.py" or is_test_file(file)
            or TEST_FOLDERS.intersection(path.parts[:-1])
        ):
            continue
        source = file.read_bytes()
        try:
            source.decode("utf-8")  # editing relies on UTF-8 byte offsets
            yield path.as_posix(), ast.parse(source)
        except (SyntaxError, ValueError):
            continue


def byte_range(source: bytes, node: ast.AST) -> tuple[int, int]:
    """Where a node starts and ends in the encoded source."""
    lines = source.splitlines(keepends=True)
    start = sum(map(len, lines[:node.lineno - 1])) + node.col_offset
    end = sum(map(len, lines[:node.end_lineno - 1])) + node.end_col_offset
    return start, end


def remove_item(source: bytes, items: list[tuple[ast.AST, ast.AST]], index: int) -> bytes:
    """Remove one item from a comma-separated list, together with one comma."""
    def start(i: int) -> int:
        return byte_range(source, items[i][0])[0]

    def end(i: int) -> int:
        return byte_range(source, items[i][1])[1]

    if index + 1 < len(items):
        return source[:start(index)] + source[start(index + 1):]
    if index > 0:
        return source[:end(index - 1)] + source[end(index):]
    rest = source[end(index):]
    if rest.lstrip().startswith(b","):
        rest = rest.lstrip()[1:]
    return source[:start(index)] + rest


def last_condition(test: ast.expr) -> ast.expr:
    """The last part of an `or`, or the whole condition."""
    if isinstance(test, ast.BoolOp) and isinstance(test.op, ast.Or):
        return test.values[-1]
    return test


def remove_condition(source: bytes, check: ast.If) -> bytes:
    """Remove the last part of an `or`, or else the whole `if` with its lines."""
    if isinstance(check.test, ast.BoolOp):
        kept, removed = check.test.values[-2:]
        start, end = byte_range(source, kept)[1], byte_range(source, removed)[1]
        return source[:start] + source[end:]
    lines = source.splitlines(keepends=True)
    return b"".join(lines[:check.lineno - 1] + lines[check.end_lineno:])


def fingerprint(root: Path) -> str:
    digest = hashlib.sha256()
    for path, file in sorted((f.relative_to(root).as_posix(), f) for f in project_files(root)):
        digest.update(path.encode("utf-8", "surrogateescape") + b"\0")
        digest.update(hashlib.sha256(file.read_bytes()).digest())
    return digest.hexdigest()


def copy_project(source: Path, dest: Path) -> None:
    # List everything first, so a destination inside the source is never copied into itself.
    for folder, files in list(_walk(source)):
        target = dest / folder.relative_to(source)
        target.mkdir(parents=True, exist_ok=True)
        for file in files:
            shutil.copyfile(file, target / file.name)


def _hosts(address: str) -> list[str]:
    """Host names in the part of a database URL after "://"."""
    address = re.sub(r"\{[^{}]*\}", "", address)  # f-string values are not hard-coded
    hosts = address.split("?")[0].rsplit("@", 1)[-1].split("/")[0]
    return [host.split(":")[0] for host in hosts.split(",")]


def scan_for_remote_databases(root: Path) -> None:
    for file in project_files(root):
        if file.suffix.lower() not in SCANNED_SUFFIXES and file.name.lower() not in KEPT_FILES:
            continue
        text = file.read_text(encoding="utf-8", errors="replace")
        for match in DATABASE_URL.finditer(text):
            if any("." in host and host != "127.0.0.1" for host in _hosts(match[1])):
                raise LabError(
                    "remote_database",
                    f"{file.relative_to(root).as_posix()} contains the address of a remote "
                    "database. PatchLab stopped before running any project code, so that "
                    "database is not touched. Move the address to your .env file, or use "
                    "a sample app.",
                )
