"""A pass is told apart from a look that never happened."""

import json
import pathlib
import subprocess
import sys
import tempfile

import support
from building import Building
from checking import Check, Excused, Seen, by_wish, run_one


def result(function, serves=("dry",)):
    return run_one(Check("a check", tuple(serves), function), Building([]))


def test_what_was_seen_and_what_was_found_are_kept_apart():
    def good(_):
        yield Seen("3 doors")

    def bad(_):
        yield Seen("3 doors")
        yield "the third one hits a wall"

    assert result(good).passed and str(result(good)) == "PASS a check: 3 doors"
    assert result(bad).findings == ("the third one hits a wall",)


def test_an_excuse_is_told_with_how_often_and_the_largest_case():
    def excuses(_):
        yield Seen("3 pairs")
        yield Excused("pipes run in walls", "a thin pipe in a wall", 1.0)
        yield Excused("pipes run in walls", "a lamp that is lost in a wall", 9.0)
        yield Excused("a sleeve", "a pipe in its sleeve", 5.0)

    said = result(excuses)
    assert said.passed and said.excuses == [("pipes run in walls", 2, "a lamp that is lost in a wall"), ("a sleeve", 1, "a pipe in its sleeve")]
    assert "excused 2 x pipes run in walls; the largest: a lamp that is lost in a wall" in str(said)


def tried(near, size=7):
    """What try_checks says about a building with one check, which excuses two things, and a fault that is planted beside one of the excuses"""
    checks = """
from checking import Excused, Seen, check
read = lambda model: __import__("json").loads(open(model).read())["parts"] if isinstance(model, str) else model["parts"]
@check("nothing is large")
def small(parts):
    yield Seen(len(parts))
    for size in parts:
        yield Excused("small ones do no harm", str(size), size) if size < 5 else Excused("ten is what was asked for", "10") if size == 10 else f"{size} is large"
@check("a check that no fault names")
def untried(parts):
    yield Seen(len(parts))
    yield Excused("nobody has tried this one", "1")
"""
    with tempfile.TemporaryDirectory() as d:
        at = pathlib.Path(d)
        (at / "its_checks").mkdir()
        (at / "its_checks/__init__.py").write_text(checks)
        (at / "model.json").write_text(json.dumps({"parts": [1, 2, 10]}))
        (at / "faults.py").write_text(
            f"def grow(parts):\n    parts[0] = {size}\n    return 1\n\n\nFAULTS = [('one has grown', grow, 'nothing is large', {near!r})]\n"
        )
        command = [sys.executable, support.SCRIPTS / "try_checks.py", at / "model.json", at / "its_checks", at / "faults.py"]
        r = subprocess.run(command, capture_output=True, text=True, cwd=d)
        return r.returncode, r.stdout + r.stderr


def test_the_trial_names_the_excuses_that_nobody_has_tried():
    ended, said = tried("small ones do no harm")
    assert not ended and "1 of 3 excuses have a planted fault beside them" in said, said
    assert "\n  nothing is large: ten is what was asked for" in said and "\n  a check that no fault names: nobody has tried this one" in said, said
    ended, said = tried("small ones do no harm", size=3)
    assert ended and "NOT NOTICED" in said and "0 of 3 excuses" in said, "a fault that nobody noticed has tried nothing: " + said
    ended, said = tried("an excuse that nobody makes")
    assert ended and "names an excuse that its check did not use: an excuse that nobody makes" in said, said


def test_a_check_that_looked_at_nothing_does_not_pass():
    assert not result(lambda _: iter(())).passed


def test_a_name_that_is_gone_is_a_finding_and_no_pass():
    def asks(building):
        yield Seen("the grease trap")
        yield from building.named("Grease trap")

    assert "Grease trap" in result(asks).findings[0]


def test_a_check_that_breaks_down_is_a_finding():
    def broken(_):
        yield Seen("something")
        raise ZeroDivisionError("one slip")

    assert "could not look" in result(broken).findings[0]


def test_findings_go_to_every_wish_that_the_check_serves():
    def bad(_):
        yield Seen("one")
        yield "wrong"

    assert by_wish([result(bad, ("dry", "calm"))]) == {"dry": ["a check: wrong"], "calm": ["a check: wrong"]}
    assert by_wish([result(bad, ())]) == {"": ["a check: wrong"]}


support.run(globals())
