"""A pass is told apart from a look that never happened."""

import support  # noqa: F401
from building import Building
from checking import Check, Seen, by_wish, run_one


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
