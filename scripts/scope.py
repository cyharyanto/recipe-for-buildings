#!/usr/bin/env python3
"""Which costly parts of the check can a change affect? Prints them in one line, or nothing when words were all that changed.

  python3 scripts/scope.py --since REF     the files that differ from REF
  python3 scripts/scope.py FILE ...        these files

The examples are calculated and built to prove the tools, and that takes most of the time. A changed sentence cannot break them. So:

  words, pictures, prompts     nothing costly. Links, format and private data are always checked
  examples/NAME/               the tests, and that example
  a tool, a standard, a test   the tests, and every example, because each of them stands on the tools
  anything not named here      everything, because a file that nobody thought of is no reason to look away
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TESTS = "tests"
WORDS = re.compile(
    r"(.+\.md|LICENSE|\.gitignore|package\.json|ruff\.toml|docs/images/[^/]+|(agents|judges|prompts)/[^/]+\.yaml|\.claude/skills/[^/]+|\.agents/skills/[^/]+)"
)
EXAMPLE = re.compile(r"examples/([^/]+)/.+")


def examples():
    return sorted(f.parent.name for f in ROOT.glob("examples/*/build.py"))


def scope(files, known=None):
    known = examples() if known is None else known
    out = set()
    for file in files:
        if WORDS.fullmatch(file):
            continue
        hit = EXAMPLE.fullmatch(file)
        out |= {TESTS, hit[1]} if hit and hit[1] in known else {TESTS, *known}
    return [TESTS, *sorted(out - {TESTS})] if out else []


def changed(ref):
    r = subprocess.run(["git", "diff", "--name-only", "--no-renames", "-z", ref, "--"], cwd=ROOT, capture_output=True, text=True, check=True)
    new = subprocess.run(["git", "ls-files", "--others", "--exclude-standard", "-z"], cwd=ROOT, capture_output=True, text=True, check=True)
    return [f for f in (r.stdout + new.stdout).split("\0") if f]


if __name__ == "__main__":
    given = sys.argv[1:]
    if not given:
        raise SystemExit(__doc__)
    print(*scope(changed(given[1]) if given[0] == "--since" and len(given) == 2 else given))
