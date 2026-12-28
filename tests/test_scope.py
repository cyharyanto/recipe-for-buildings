"""What is left out of a check cannot be broken by the change, and what nobody thought of is never left out. Needs nothing installed."""

import sys

import support

sys.path.insert(0, str(support.ROOT / "scripts"))
from scope import examples, scope  # noqa: E402 - it lies beside check.sh

TWO = ["house", "school"]


def test_words_build_nothing():
    assert scope(["README.md", "skills/design-buildings/references/living.md", "examples/house/README.md", "judges/a.yaml", "docs/images/bars.jpg"], TWO) == []


def test_an_example_builds_itself_and_no_other():
    assert scope(["examples/house/doors.py", "README.md"], TWO) == ["tests", "house"]
    assert scope(["examples/school/result/school.json"], TWO) == ["tests", "school"]


def test_a_tool_or_a_standard_builds_every_example():
    for file in ("skills/design-buildings/scripts/checking.py", "skills/design-buildings/standards/indonesia.json", "tests/support.py"):
        assert scope([file], TWO) == ["tests", "house", "school"], file


def test_what_nobody_thought_of_builds_everything():
    for file in (".github/workflows/ci.yml", "scripts/check.sh", "Makefile", "examples/new/plan.py", "skills/design-buildings/scripts/notes.txt"):
        assert scope([file, "README.md"], TWO) == ["tests", "house", "school"], file


def test_the_examples_are_found():
    assert "twin-house" in examples()


support.run(globals())
