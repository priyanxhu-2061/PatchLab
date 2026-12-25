"""PatchLab's command line. Every command prints one JSON object to stdout."""

import argparse
import json
import sys
from pathlib import Path

from plab import lab, scan
from plab.errors import LabError
from plab.recipes import RECIPES


ANY = True  # --sample without a name


class Parser(argparse.ArgumentParser):
    def error(self, message: str):
        raise LabError("bad_arguments", message)


def start(options: argparse.Namespace) -> dict:
    if options.sample:
        python = options.python or lab.sample_python(options.setup)
        project = lab.choose_sample() if options.sample is ANY else lab.SAMPLE_APPS[options.sample]
        state = lab.create_lab(project, python, options.recipe, options.level)
    else:
        state = lab.create_lab(
            options.project, options.python, options.recipe, options.level
        )
    return {
        "app": Path(state.project).name,
        "lab_id": state.lab_id,
        "level": state.level,
        "briefing": RECIPES[state.recipe_id].briefing,
        "folder": state.folder,
        "has_project_tests": state.has_project_tests,
        **({} if state.disguised else {"disguised": False}),
    }


def scan_command(options: argparse.Namespace) -> dict:
    return scan.scan_report(options.project)


def trial(options: argparse.Namespace) -> dict:
    return {"projects": lab.trial(options.projects, options.python)}


def hint(options: argparse.Namespace) -> dict:
    return lab.hint(options.lab)


def check(options: argparse.Namespace) -> dict:
    return lab.check(options.lab)


def review(options: argparse.Namespace) -> dict:
    return lab.review(options.lab, options.give_up)


def parse(arguments: list[str]) -> argparse.Namespace:
    parser = Parser(prog="patchlab")
    commands = parser.add_subparsers(required=True, dest="command")

    command = commands.add_parser("start", help="create a lab")
    command.set_defaults(run=start)
    source = command.add_mutually_exclusive_group(required=True)
    source.add_argument("--project", type=Path, help="folder of a FastAPI project")
    source.add_argument(
        "--sample", nargs="?", const=ANY, choices=[*lab.SAMPLE_APPS],
        help="use a bundled sample app; without a name, PatchLab chooses one",
    )
    command.add_argument("--setup", action="store_true", help="install the sample apps' packages")
    command.add_argument("--python", type=Path, help="the project's Python, if not in .venv")
    command.add_argument("--recipe", help="bug to plant")
    command.add_argument(
        "--level", choices=lab.LEVELS, help=f"default: {lab.DEFAULT_LEVEL}, or the recipe's level"
    )

    for name, run, text in [
        ("hint", hint, "show the next hint"),
        ("check", check, "grade the fix"),
        ("review", review, "explain a finished lab"),
    ]:
        command = commands.add_parser(name, help=text)
        command.set_defaults(run=run)
        command.add_argument("--lab", metavar="ID", help="such as lab-2; default: the newest lab")
    command.add_argument("--give-up", action="store_true", help="show the answer now")

    command = commands.add_parser("scan", help="list routes that may be missing a login check")
    command.set_defaults(run=scan_command)
    command.add_argument("--project", type=Path, required=True, help="folder to read")

    command = commands.add_parser("trial", help="test projects without keeping a lab")
    command.set_defaults(run=trial)
    command.add_argument("projects", type=Path, nargs="+", metavar="PATH")
    command.add_argument("--python", type=Path, help="Python for all projects, if not in .venv")
    return parser.parse_args(arguments)


def main(arguments: list[str]) -> int:
    try:
        options = parse(arguments)
        result = {"ok": True, **options.run(options)}
    except LabError as error:
        result = {"ok": False, "code": error.code, "message": error.message}
    except Exception as error:
        # Keep the promise of one JSON object, even for a bug in PatchLab itself.
        result = {
            "ok": False, "code": "internal_error",
            "message": f"PatchLab hit an unexpected error: {type(error).__name__}.",
        }
    print(json.dumps(result))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
