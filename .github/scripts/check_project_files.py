#!/usr/bin/env python3
"""Fails when a pull request tracks a file under proyectos/ outside the allowlist, see ADR 0003.

Real projects hold company data. .gitignore does not stop `git add -f`, so the Policy workflow
runs this on the files of the head commit and on every file that any commit of the PR added or
changed: a file removed later is still readable in the history of the pull request.
Usage: check_project_files.py BASE_SHA HEAD_SHA, from inside the repository.
Exit code: 0 when all is allowed, 1 when a file is not, 2 when git cannot be read.
"""
import subprocess
import sys

ROOT = "proyectos"
README = f"{ROOT}/README.md"
TEMPLATE = f"{ROOT}/_plantilla-proyecto/"
# Folders with invented data only
EXAMPLES = (f"{ROOT}/ejemplo-dmaic/", f"{ROOT}/ejemplo-plantillas-nuevas/")


def allowed(path: str) -> bool:
    """True when the path is outside proyectos/ or is part of the allowlist."""
    # Windows and macOS merge Proyectos/ with proyectos/, so any casing is checked
    lower = path.lower()
    if lower != ROOT and not lower.startswith(f"{ROOT}/"):
        return True
    if path == README or path.startswith(EXAMPLES):
        return True
    if path.startswith(TEMPLATE):
        return path == f"{TEMPLATE}estado.md" or path.rsplit("/", 1)[-1] == ".gitkeep"
    return False


def git_paths(*args: str) -> set[str]:
    """Run git with NUL separated output and return the paths."""
    out = subprocess.run(["git", *args], capture_output=True, check=True).stdout
    return {p.decode("utf-8", "replace") for p in out.split(b"\0") if p}


def forbidden(base: str, head: str) -> list[str]:
    paths = git_paths("ls-tree", "-r", "-z", "--full-tree", "--name-only", head)
    # -m also shows what a merge commit brings in, --no-renames reports a moved file as added
    paths |= git_paths("log", "-m", "--no-renames", "--diff-filter=d", "--name-only",
                       "--ignore-submodules=none", "--no-relative", "--format=", "-z", f"{base}..{head}")
    return sorted(p for p in (path.lstrip("\n") for path in paths) if not allowed(p))


def main(argv: list[str]) -> int:
    if len(argv) != 2 or not all(argv):
        print("Usage: check_project_files.py BASE_SHA HEAD_SHA")
        return 2
    try:
        bad = forbidden(*argv)
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"Could not read the files with git: {error}")
        return 2
    for path in bad:
        # A crafted file name must not write a workflow command: ascii() removes newlines,
        # and the runner also reads "##[" anywhere in a line
        safe = ascii(path).replace("#", "\\x23")
        print(f"Not allowed under {ROOT}/: {safe}")
    if bad:
        print("Real projects are never committed (ADR 0003).")
        print("Deleting the file in a new commit is not enough: it stays in the history of the PR.")
        print("Do not force push or rewrite the branch to make this pass.")
        print("Stop and tell the owner, see SECURITY.md.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
