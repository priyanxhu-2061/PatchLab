"""Rename local variables, so that a file comparison does not point straight at the bug."""

import ast
import random
from pathlib import Path

from plab.workspace import parse_project

FunctionNode = ast.FunctionDef | ast.AsyncFunctionDef
SUFFIX = "_value"
RISKY_NODES = (
    ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda, ast.ListComp, ast.SetComp,
    ast.DictComp, ast.GeneratorExp, ast.Global, ast.Nonlocal,
)
RISKY_NAMES = {"locals", "vars", "dir", "eval", "exec"}


def disguise(root: Path, seed: int, limit: int = 8) -> list[str]:
    """Rename local variables in up to `limit` files. Returns the changed files."""
    choose = random.Random(seed)
    renames = []
    for file, tree in parse_project(root):
        functions = [found for f in _outer_functions(tree) if (found := _renamable(f))]
        if functions:
            renames.append((file, functions))
    changed = []
    for file, functions in sorted(choose.sample(renames, min(limit, len(renames)))):
        # At least one function per file, and about half of the others.
        first = choose.randrange(len(functions))
        chosen = [f for i, f in enumerate(functions) if i == first or choose.random() < 0.5]
        if _rename(root / file, [place for names in chosen for place in names]):
            changed.append(file)
    return changed


def _outer_functions(tree: ast.Module) -> list[FunctionNode]:
    """Functions and methods, but not functions inside other functions."""
    found, bodies = [], [tree.body]
    while bodies:
        for node in bodies.pop():
            if isinstance(node, FunctionNode):
                found.append(node)
            elif isinstance(node, ast.ClassDef):
                bodies.append(node.body)
    return found


def _renamable(function: FunctionNode) -> list[tuple[int, int, str]]:
    """Line, byte column and name of each use of a local variable that is safe to rename."""
    nodes = [node for statement in function.body for node in ast.walk(statement)]
    names = [node for node in nodes if isinstance(node, ast.Name)]
    if any(isinstance(n, RISKY_NODES) for n in nodes) or RISKY_NAMES & {n.id for n in names}:
        return []

    args = function.args
    taken = {
        a.arg for a in [*args.posonlyargs, *args.args, *args.kwonlyargs, args.vararg, args.kwarg]
        if a
    }
    for node in nodes:
        # Names that are bound in another way than by an ast.Name node.
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            taken |= {(alias.asname or alias.name).split(".")[0] for alias in node.names}
        elif isinstance(node, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar)):
            taken.add(node.name)
        elif isinstance(node, ast.MatchMapping):
            taken.add(node.rest)
        elif isinstance(node, ast.JoinedStr):
            # Positions inside f-strings are wrong before Python 3.12, and {x=} prints the name.
            taken |= {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}

    used = taken | {name.id for name in names}
    local = {
        name.id for name in names
        if isinstance(name.ctx, ast.Store) and name.id not in taken
        and not name.id.startswith("_") and name.id + SUFFIX not in used
    }
    return [(n.lineno, n.col_offset, n.id) for n in names if n.id in local]


def _rename(file: Path, places: list[tuple[int, int, str]]) -> bool:
    lines = file.read_bytes().splitlines(keepends=True)
    for line, column, name in sorted(places, reverse=True):
        code, end = lines[line - 1], column + len(name.encode())
        if code[column:end] != name.encode():
            return False
        lines[line - 1] = code[:end] + SUFFIX.encode() + code[end:]
    changed = b"".join(lines)
    try:
        ast.parse(changed)
    except (SyntaxError, ValueError):
        return False
    file.write_bytes(changed)
    return True
